"""SafeMate API 서버 (FastAPI)

실행:  uvicorn main:app --reload --host 0.0.0.0 --port 8000
문서:  http://127.0.0.1:8000/docs  (각 API를 브라우저에서 바로 시험해 볼 수 있다)

- /detect 는 detect/detector.py — 저장소 model/best_model_seed42 (태경, M4b) 또는 SAFEMATE_MODEL_DIR. 모델을 못 쓰면 mock 규칙.
- /explain 은 rag/ (예원, 공식 자료 검색 + Gemini). rag 패키지·GOOGLE_API_KEY 가 없으면 mock_logic 의 예시 설명.
- /respond 는 respond/responder.py (수빈) — 공식 절차 DB(respond/data/response_procedures.json)의 선택 규칙을 쓴다.
- /ocr 은 ocr/ 폴더 (기본 EasyOCR). 이미지는 저장하지 않는다.
- /collect 는 사용자가 '서비스 개선 참여'를 켠 경우에만 앱이 부른다. 개인정보를 가린 문자만 저장한다.
- /admin/* 은 SAFEMATE_ADMIN_TOKEN 환경변수를 정해야 열린다 (모델 담당자용 데이터 내려받기).
"""
import csv
import io
import logging
import os
import secrets
from contextlib import asynccontextmanager
from urllib.parse import quote

from fastapi import FastAPI, File, Header, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

# 기능별 폴더 — 각 담당자의 코드. main.py 는 부르기만 한다.
import ocr as ocr_lib            # ocr/      캡처 → 글자 (유진). 아래 /ocr 엔드포인트 함수 이름과 겹치지 않게 ocr_lib
from detect import detector      # detect/   스미싱 판정 (태경 모델)
from respond import responder    # respond/  대응 절차 (수빈)
from common import db, mock_logic
from common.privacy import mask_text
from schemas import (
    CollectRequest, CollectResponse, DamageState, DetectRequest, DetectResponse, ExplainRequest, ExplainResponse,
    FeedbackRequest, OcrResponse, RespondResponse,
)

logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(name)s  %(message)s")
log = logging.getLogger("safemate")



# ---- /explain: 예원님 RAG (server/rag). 못 쓰면 데모용 mock 설명으로 앱 흐름은 유지한다 ----
# SAFEMATE_EXPLAIN = auto(기본: 쓸 수 있으면 RAG) / rag(RAG 만, 안 되면 503) / mock(항상 예시 설명)
EXPLAIN_MODE = os.environ.get("SAFEMATE_EXPLAIN", "auto").lower()
try:
    from rag import RagUnavailable, explain as rag_explain, warmup as rag_warmup
except ImportError:  # yewon 브랜치를 합치기 전이면 rag 폴더가 없다
    rag_explain = rag_warmup = None

    class RagUnavailable(RuntimeError):
        pass

_rag_ready = False


def _start_rag() -> str:
    global _rag_ready
    if EXPLAIN_MODE == "mock":
        return "mock (SAFEMATE_EXPLAIN=mock)"
    if rag_explain is None:
        return "mock (server/rag 없음)"
    if not os.environ.get("GOOGLE_API_KEY"):
        return "mock (GOOGLE_API_KEY 없음)" if EXPLAIN_MODE == "auto" else "rag (GOOGLE_API_KEY 없음 → 503)"
    try:
        rag_warmup()  # bge-m3·검색 DB를 미리 불러와 첫 요청이 느려지지 않게 (처음엔 모델 다운로드로 오래 걸림)
        _rag_ready = True
        return "rag"
    except Exception as e:  # 패키지 미설치(ImportError)나 RagUnavailable
        log.warning("RAG 준비 실패: %s", e)
        return f"mock (RAG 준비 실패: {type(e).__name__})" if EXPLAIN_MODE == "auto" else "rag (준비 실패 → 503)"


_explain_engine = "mock"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    global _explain_engine
    db.init()
    detector.load()  # 모델을 못 쓰면 이유를 로그에 남기고 mock 규칙
    _explain_engine = _start_rag()
    log.info("OCR: %s / 탐지: %s / 설명: %s / 수집 DB: %s", ocr_lib.ENGINE, detector.name(), _explain_engine, db.DB_PATH)
    yield


app = FastAPI(title="SafeMate API", version="0.2.0", lifespan=lifespan)
# 앱은 직접 호출하므로 보통 필요 없지만, 브라우저에서 시험해 볼 때를 위해 열어 둔다.
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

MAX_IMAGE_BYTES = 10 * 1024 * 1024


@app.get("/health")
def health():
    return {"ok": True, "ocr_engine": ocr_lib.ENGINE, "detector": detector.name(), "hold_band": detector.hold_band(),
            "explain": _explain_engine}


@app.post("/detect", response_model=DetectResponse)
def detect(req: DetectRequest):
    # 탐지 모델: SAFEMATE_MODEL_DIR 을 정하면 학습한 모델, 아니면 mock 규칙 (detect/detector.py)
    #   모델 입력은 model_preprocess.preprocess_for_model 로 학습 데이터와 같은 형태([URL], [PHONE])로 바꾼다.
    return detector.detect(req.text, req.sender or "")


@app.post("/explain", response_model=ExplainResponse)
def explain(req: ExplainRequest):  # async 가 아닌 def: 검색·Gemini 가 무거워 스레드에서 돈다
    # 예원님 RAG: user_status 가 None 이면 질문 전(s0), 있으면 6개 답으로 검색 단계(s0~s7)를 고른다.
    # 근거를 못 찾으면 reasons·sources 가 빈 배열 → 앱이 118·112 안내를 대신 보여 준다.
    if not _rag_ready:
        if _explain_engine.startswith("rag"):
            raise HTTPException(503, "설명 기능을 준비하지 못했어요")
        return mock_logic.explain(req.text, req.verdict, req.user_status)
    try:
        return rag_explain(req.text, req.verdict, req.user_status)
    except ValueError as e:  # safe 판정이거나 빈 문자
        raise HTTPException(422, str(e))
    except RagUnavailable as e:  # 키·검색 DB 문제, Gemini 시간 초과
        log.warning("RAG 실패: %s", e)
        raise HTTPException(503, "설명을 불러오지 못했어요")


def _app_url(u: str | None) -> str | None:
    # 원문 주소에 한글이 그대로 든 경우(예: searchWrd=스미싱)가 있어 휴대폰에서 열리게 인코딩한다
    return quote(u, safe=":/?=&%#~+,;@!$'()*[]") if u else None


def respond_steps(state: DamageState) -> RespondResponse:
    """수빈님 responder.py 결과 + 원문 링크 인코딩. respond/eval/eval_respond.py 와 테스트도 이 함수를 쓴다."""
    res = responder.respond(state)
    for step in res.steps:
        step.url = _app_url(step.url)
    return res


@app.post("/respond", response_model=RespondResponse)
def respond(state: DamageState):
    # 절차 선택·문구는 responder.py(수빈)와 절차 DB 그대로. 앱이 링크를 열 수 있게 주소만 인코딩한다.
    return respond_steps(state)


@app.post("/ocr", response_model=OcrResponse)
def ocr(image: UploadFile = File(...)):
    if not (image.content_type or "").startswith("image/"):
        raise HTTPException(400, "이미지 파일만 올릴 수 있어요")
    data = image.file.read(MAX_IMAGE_BYTES + 1)
    if len(data) > MAX_IMAGE_BYTES:
        raise HTTPException(413, "이미지가 너무 커요 (10MB 이하)")
    try:
        r = ocr_lib.read_text(data)  # 메모리에서만 읽고 버린다
    except Exception:
        log.exception("OCR 실패")
        raise HTTPException(500, "문자를 읽는 중 문제가 생겼어요")
    return OcrResponse(text=r.text, confidence=r.confidence, engine=r.engine, sender=r.sender)


# ---------------- 서비스 개선용 데이터 (동의한 사용자만) ----------------

@app.post("/collect", response_model=CollectResponse)
def collect(req: CollectRequest):
    masked, counts = mask_text(req.text)  # 앱에서 이미 가렸지만 한 번 더
    sid = db.add_submission(
        text_masked=masked, mask_counts=counts, sender_type=req.sender_type, input_method=req.input_method,
        verdict=req.verdict, score=req.score, model=req.model, app_version=req.app_version,
    )
    return CollectResponse(id=sid)


@app.post("/collect/{sid}/feedback")
def feedback(sid: str, req: FeedbackRequest):
    if not db.set_feedback(sid, req.label, req.user_label):
        raise HTTPException(404, "해당 기록이 없어요")
    return {"ok": True}


def _check_admin(token: str | None):
    expected = os.environ.get("SAFEMATE_ADMIN_TOKEN")
    if not expected:
        raise HTTPException(403, "SAFEMATE_ADMIN_TOKEN 환경변수를 정해야 쓸 수 있어요")
    if not token or not secrets.compare_digest(token, expected):
        raise HTTPException(401, "토큰이 맞지 않아요")


# 토큰은 헤더(X-Admin-Token)나 주소 뒤 ?token= 으로 넣는다 (브라우저에서 바로 열 수 있게)
@app.get("/admin/stats")
def admin_stats(token: str | None = None, x_admin_token: str | None = Header(None)):
    _check_admin(x_admin_token or token)
    return db.stats()


@app.get("/admin/export.csv")
def admin_export(only_labeled: bool = False, token: str | None = None, x_admin_token: str | None = Header(None)):
    """모델 담당자용. 엑셀에서 한글이 깨지지 않게 UTF-8 BOM을 붙인다."""
    _check_admin(x_admin_token or token)
    buf = io.StringIO()
    buf.write("﻿")
    w = csv.writer(buf)
    w.writerow(db.EXPORT_COLUMNS)
    w.writerows(db.export_rows(only_labeled))
    buf.seek(0)
    return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv; charset=utf-8",
                             headers={"Content-Disposition": "attachment; filename=safemate_collected.csv"})
