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
from pathlib import Path

from common.privacy import mask_text

from . import RagUnavailable
from .postprocess import build_response, merge_sms_info, parse_reasons
from .prompts import SYSTEM, TYPE_SYSTEM, build_prompt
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


def _ask_llm(system, user, deadline, json_mode=False, max_tokens=1500, retries=3):
    """429(사용량 초과)·503(서버 혼잡)이면 남은 시간 안에서 기다렸다 재시도"""
    st = _load()
    types = st["types"]
    cfg = dict(system_instruction=system, max_output_tokens=max(max_tokens, 1024))
    if json_mode:
        cfg["response_mime_type"] = "application/json"
    wait = 2.0
    for i in range(retries + 1):
        try:
            r = st["client"].models.generate_content(
                model=LLM_MODEL, contents=user, config=types.GenerateContentConfig(**cfg))
            return r.text or ""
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

    # 1) 문자 유형 분석 — 실패해도 정규식 결과만으로 계속
    try:
        llm_line = _ask_llm(TYPE_SYSTEM, safe_text, deadline, max_tokens=100)
    except Exception as e:
        log.warning("유형 분석 실패, 정규식만 사용 (%s)", str(e)[:40])
        llm_line = ""
    sms_info = merge_sms_info(llm_line, text)

    # 2) 검색
    try:
        results = _retrieve(f"{text}\n{sms_info}", f"{situation}\n{sms_info}", stages)
    except Exception as e:
        raise RagUnavailable(f"검색 실패: {str(e)[:60]}") from e
    if not results:
        return {"reasons": [], "sources": []}

    # 3) 위험 이유 생성
    try:
        raw = _ask_llm(SYSTEM, build_prompt(sms_info, safe_text, verdict, situation, results),
                       deadline, json_mode=True)
    except Exception as e:
        raise RagUnavailable(f"설명 생성 실패: {str(e)[:60]}") from e

    res = build_response(parse_reasons(raw), results)
    log.info("explain 완료: 단계 %s, 이유 %d개, %.1f초", stages, len(res["reasons"]), time.time() - t0)
    return res
