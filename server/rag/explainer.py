"""/explain 본체: 검색 DB(Chroma) + bge-m3 임베딩 + Gemini.

환경변수
- GOOGLE_API_KEY       (필수) Gemini API 키. 코드·깃에 넣지 말 것
- SAFEMATE_CHROMA_DIR  (선택) 검색 DB 폴더. 기본값: server/rag/chroma_db
- SAFEMATE_RAG_MODEL   (선택) 기본값: gemini-3.1-flash-lite
- SAFEMATE_RAG_DEADLINE(선택) /explain 한 번에 쓰는 최대 시간(초). 기본값 25 (앱 대기 30초)

문자 원문·전화번호·URL은 로그에 남기지 않습니다.
Gemini(외부)로는 개인정보를 가린 문자만 보냅니다 (common/privacy.py, 앱 mask.ts 와 같은 규칙).
링크·전화번호 포함 여부와 검색(노트북 안에서 실행)은 원문으로 합니다.
"""
import logging
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from pathlib import Path

from common.privacy import mask_text

from . import RagUnavailable
from .postprocess import build_response, has_link, has_risk_signal, merge_sms_info, parse_reasons
from .prompts import RETRY_NOTE, SYSTEM, TYPE_SYSTEM, build_prompt
from .stages import describe_situation, map_status_to_stages

log = logging.getLogger("safemate.rag")

CHROMA_DIR = os.environ.get("SAFEMATE_CHROMA_DIR", str(Path(__file__).parent / "chroma_db"))
COLLECTION = "phishing_guide"
EMBED_MODEL = "BAAI/bge-m3"
LLM_MODEL = os.environ.get("SAFEMATE_RAG_MODEL", "gemini-3.1-flash-lite")
DEADLINE = float(os.environ.get("SAFEMATE_RAG_DEADLINE", "25"))
TOP_K = 5          # 검색 개수 = 평가 k (Recall@5)
K_COMMON = 2       # 질문 후 재호출 때 공통(s0) 자리 수
VERDICTS = {"smishing", "suspicious"}

# 시간 배분 (DEADLINE 안에서)
CALL_TIMEOUT = 15.0   # Gemini 한 번 호출의 최대 시간(초). 남은 시간이 더 짧으면 남은 시간까지만
TYPE_BUDGET = 8.0     # 유형 분석에 쓰는 최대 시간. 생성에 쓸 시간을 먼저 남겨 둠 (6초는 Gemini가 느릴 때 자주 실패)
MIN_GEN_TIME = 8.0    # 유형 분석 전에 이만큼 남아 있지 않으면 유형 분석을 건너뜀(정규식만 사용)
RETRY_MIN_TIME = 6.0  # suspicious 빈 배열 재생성은 이만큼 남았을 때만

_pool = ThreadPoolExecutor(max_workers=8, thread_name_prefix="rag-llm")


_lock = threading.Lock()
_state = {}


def _load():
    """임베딩 모델·DB·Gemini 클라이언트를 처음 한 번만 불러옴"""
    if _state:
        return _state
    with _lock:
        if _state:
            return _state
        api_key = os.environ.get("GOOGLE_API_KEY") or os.environ.get("GEMINI_API_KEY")
        if not api_key:
            raise RagUnavailable("GOOGLE_API_KEY 환경변수가 없습니다")
        if not Path(CHROMA_DIR).is_dir():
            raise RagUnavailable(f"검색 DB 폴더가 없습니다: {CHROMA_DIR}")

        from google import genai
        from google.genai import types
        from langchain_chroma import Chroma
        from langchain_huggingface import HuggingFaceEmbeddings

        t0 = time.time()
        emb = HuggingFaceEmbeddings(model_name=EMBED_MODEL, encode_kwargs={"normalize_embeddings": True})
        db = Chroma(collection_name=COLLECTION, embedding_function=emb, persist_directory=CHROMA_DIR)
        n = db._collection.count()
        if n == 0:
            raise RagUnavailable("검색 DB가 비어 있습니다")
        client = genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=15_000))
        _state.update(db=db, client=client, types=types)
        log.info("RAG 준비 완료: 청크 %d개, %.1f초", n, time.time() - t0)
    return _state


def warmup():
    """서버 시작 때 한 번 호출하면 첫 요청이 느려지지 않습니다 (bge-m3 로딩)."""
    _load()


def _remaining(deadline):
    return deadline - time.time()


def _ask_llm(system, user, deadline, json_mode=False, max_tokens=1500, retries=3):
    """429(사용량 초과)·503(서버 혼잡)이면 남은 시간 안에서 기다렸다 재시도.
    호출 하나가 deadline을 넘기지 않도록, 매번 '남은 시간'까지만 기다립니다.
    (시간을 넘기면 응답을 버리고 TimeoutError — 재시도하지 않음)"""
    st = _load()
    types = st["types"]
    cfg = dict(system_instruction=system, max_output_tokens=max(max_tokens, 1024))
    if json_mode:
        cfg["response_mime_type"] = "application/json"
    wait = 2.0
    for i in range(retries + 1):
        limit = min(CALL_TIMEOUT, _remaining(deadline))
        if limit <= 0.5:
            raise TimeoutError("Gemini 호출 시간 부족")
        fut = _pool.submit(st["client"].models.generate_content,
                           model=LLM_MODEL, contents=user, config=types.GenerateContentConfig(**cfg))
        try:
            return fut.result(timeout=limit).text or ""
        except FutureTimeout:
            fut.cancel()
            raise TimeoutError(f"Gemini 응답 {limit:.1f}초 초과") from None
        except Exception as e:
            msg = str(e)
            retryable = any(x in msg for x in ("429", "503", "RESOURCE_EXHAUSTED", "UNAVAILABLE", "timed out", "Timeout"))
            if not retryable or i == retries or time.time() + wait > deadline:
                raise
            log.warning("Gemini 재시도 %d/%d (%s)", i + 1, retries, msg[:40])
            time.sleep(wait)
            wait *= 2


def _retrieve(query, situation_query, stages, k=TOP_K):
    """질문 전: s0에서 k개 / 질문 후: s0에서 K_COMMON개 + 사용자 피해 단계에서 나머지"""
    db = _load()["db"]
    extra = [s for s in stages if s != 0]
    if not extra:
        return db.similarity_search_with_score(query, k=k, filter={"s0": True})
    common = db.similarity_search_with_score(query, k=K_COMMON, filter={"s0": True})
    flt = {"$or": [{f"s{s}": True} for s in extra]} if len(extra) > 1 else {f"s{extra[0]}": True}
    staged = db.similarity_search_with_score(situation_query, k=k, filter=flt)
    out, seen = [], set()
    for d, s in common + staged:
        cid = f"{d.metadata['doc_id']}#{d.metadata['chunk_no']}"
        if cid not in seen:
            seen.add(cid)
            out.append((d, s))
    return out[:k]


def explain(text, verdict, user_status=None):
    """입력: text, verdict(smishing|suspicious), user_status(6개 답 dict·pydantic 또는 None)
    출력: {"reasons": [...], "sources": [...]}  (근거가 없으면 둘 다 빈 배열)
    실패: ValueError(입력 오류), RagUnavailable(DB·Gemini 사용 불가)"""
    verdict = str(getattr(verdict, "value", verdict))
    if verdict not in VERDICTS:
        raise ValueError("verdict는 smishing 또는 suspicious여야 합니다")
    text = str(text or "").strip()
    if not text:
        raise ValueError("text가 비어 있습니다")

    deadline = time.time() + DEADLINE
    t0 = time.time()
    _load()
    stages = map_status_to_stages(user_status)
    situation = describe_situation(user_status)
    # 외부(Gemini)로 나가는 문자: 전화번호·계좌·이름 등은 가리고, 링크는 도메인만 남김
    safe_text, _ = mask_text(text)

    # 1) 문자 유형 분석 — 생성에 쓸 시간을 먼저 남기고, 시간이 부족하거나 실패하면 정규식 결과만으로 계속
    llm_line = ""
    if _remaining(deadline) - TYPE_BUDGET >= MIN_GEN_TIME:
        try:
            llm_line = _ask_llm(TYPE_SYSTEM, safe_text, min(deadline, time.time() + TYPE_BUDGET),
                                max_tokens=100)
        except Exception as e:
            log.warning("유형 분석 실패, 정규식만 사용 (%s)", str(e)[:40])
    else:
        log.warning("남은 시간 부족, 유형 분석 건너뜀")
    sms_info = merge_sms_info(llm_line, text)

    # 2) 검색
    try:
        results = _retrieve(f"{text}\n{sms_info}", f"{situation}\n{sms_info}", stages)
    except Exception as e:
        raise RagUnavailable(f"검색 실패: {str(e)[:60]}") from e
    if not results:
        return {"reasons": [], "sources": []}

    # 3) 위험 이유 생성
    # 문자에 링크가 없고 사용자도 링크를 눌렀다고(예·모르겠어요) 답하지 않았으면, 링크를 이유로 쓴 것은 지어낸 것
    allow_link = has_link(text) or 2 in stages
    prompt = build_prompt(sms_info, safe_text, verdict, situation, results)
    try:
        raw = _ask_llm(SYSTEM, prompt, deadline, json_mode=True)
    except Exception as e:
        raise RagUnavailable(f"설명 생성 실패: {str(e)[:60]}") from e
    res = build_response(parse_reasons(raw), results, allow_link=allow_link)

    # 4) suspicious인데 링크·전화번호·요구 행동이 있는 문자가 빈 배열이면 한 번만 다시 생성 (규칙 10)
    if (verdict == "suspicious" and not res["reasons"] and has_risk_signal(sms_info)
            and _remaining(deadline) >= RETRY_MIN_TIME):
        try:
            raw = _ask_llm(SYSTEM, prompt + RETRY_NOTE, deadline, json_mode=True)
            res = build_response(parse_reasons(raw), results, allow_link=allow_link)
            log.info("suspicious 빈 배열 재생성: 이유 %d개", len(res["reasons"]))
        except Exception as e:
            log.warning("재생성 실패, 첫 결과 사용 (%s)", str(e)[:40])

    log.info("explain 완료: 단계 %s, 이유 %d개, %.1f초", stages, len(res["reasons"]), time.time() - t0)
    return res
