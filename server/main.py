"""SafeMate API 서버 (FastAPI)

실행:  uvicorn main:app --reload --host 0.0.0.0 --port 8000
문서:  http://127.0.0.1:8000/docs  (각 API를 브라우저에서 바로 시험해 볼 수 있다)

- /detect, /explain 은 아직 mock_logic.py 의 가짜 로직이다. 'TODO' 자리를 담당자가 바꾸면 앱은 그대로 동작한다.
- /respond 는 data/procedures.json (공식 자료 기반 절차 DB)을 쓴다.
- /ocr 은 ocr_engine.py (기본 EasyOCR). 이미지는 저장하지 않는다.
- /collect 는 사용자가 '서비스 개선 참여'를 켠 경우에만 앱이 부른다. 개인정보를 가린 문자만 저장한다.
- /admin/* 은 SAFEMATE_ADMIN_TOKEN 환경변수를 정해야 열린다 (모델 담당자용 데이터 내려받기).
"""
import csv
import io
import logging
import os
import secrets
from contextlib import asynccontextmanager

from fastapi import FastAPI, File, Header, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

import db
import mock_logic
import ocr_engine
from privacy import mask_text
from schemas import (
    CollectRequest, CollectResponse, DamageState, DetectRequest, DetectResponse, ExplainRequest, ExplainResponse,
    FeedbackRequest, OcrResponse, RespondResponse,
)

logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(name)s  %(message)s")
log = logging.getLogger("safemate")



@asynccontextmanager
async def lifespan(_app: FastAPI):
    db.init()
    log.info("OCR 엔진: %s / 수집 DB: %s", ocr_engine.ENGINE, db.DB_PATH)
    yield


app = FastAPI(title="SafeMate API", version="0.2.0", lifespan=lifespan)
# 앱은 직접 호출하므로 보통 필요 없지만, 브라우저에서 시험해 볼 때를 위해 열어 둔다.
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

MAX_IMAGE_BYTES = 10 * 1024 * 1024


@app.get("/health")
def health():
    return {"ok": True, "ocr_engine": ocr_engine.ENGINE}


@app.post("/detect", response_model=DetectResponse)
def detect(req: DetectRequest):
    # TODO(탐지 모델): TF-IDF+LR → KLUE-RoBERTa 모델을 불러와 score를 계산하도록 교체
    return mock_logic.detect(req.text, req.sender or "")


@app.post("/explain", response_model=ExplainResponse)
def explain(req: ExplainRequest):
    # TODO(설명 · RAG+LLM, 예원): ChromaDB에서 공식 문서 top-k 검색 → LLM이 이유 작성 → 근거 검증 후 반환
    #   req.user_status 가 None 이면 단계 s0(질문 전), 있으면 6개 답 → 단계 s0~s7 (팀 문서 4-4) 로 검색한다.
    #   근거를 못 찾으면 reasons, sources 를 빈 배열로 돌려준다. 앱이 118·112 안내를 대신 보여 준다.
    #   Source 에 id(문서#청크), excerpt(검색된 문단 원문), score(유사도)를 채우면 앱의 '근거 자세히 보기'에 그대로 나온다.
    #   Reason.source_ids 에는 그 이유를 쓸 때 근거로 삼은 Source.id 를 넣는다 (근거충실도 평가에 씀).
    return mock_logic.explain(req.text, req.verdict, req.user_status)


@app.post("/respond", response_model=RespondResponse)
def respond(state: DamageState):
    # 지금은 규칙 기반(절차 DB에서 선택). Response Agent(LLM)로 바꿔도 출력 절차는 STEPS 안에서만 고르게 한다.
    return mock_logic.respond(state)


@app.post("/ocr", response_model=OcrResponse)
def ocr(image: UploadFile = File(...)):
    if not (image.content_type or "").startswith("image/"):
        raise HTTPException(400, "이미지 파일만 올릴 수 있어요")
    data = image.file.read(MAX_IMAGE_BYTES + 1)
    if len(data) > MAX_IMAGE_BYTES:
        raise HTTPException(413, "이미지가 너무 커요 (10MB 이하)")
    try:
        r = ocr_engine.read_text(data)  # 메모리에서만 읽고 버린다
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
