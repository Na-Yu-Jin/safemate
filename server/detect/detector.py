"""탐지 모델 불러오기·추론

모델 폴더 찾는 순서
  1) 환경변수 SAFEMATE_MODEL_DIR (다른 모델을 시험할 때)
  2) 저장소의 model/best_model_seed42 — 태경님이 GitHub(Git LFS)에 올린 M4b KLUE-RoBERTa (기본)
  둘 다 없거나, 모델 파일이 LFS 안내 파일뿐이거나(git lfs pull 필요), torch·transformers 가 없으면
  mock_logic 의 규칙으로 판정하고 서버 시작 로그에 이유를 남긴다 (앱은 차이를 몰라도 된다).

    pip install -r requirements/model.txt
    git lfs pull        (모델 파일이 135바이트짜리 안내 파일이면)

추론 설정은 학습 노트북과 같게 맞췄다: max_length 256, truncation, return_token_type_ids=False,
softmax 의 1번(스미싱) 확률, 판정 임계값 0.5.
"""
import logging
import math
import os
import threading

from common import mock_logic
from detect.preprocess import preprocess_for_model
from schemas import DetectResponse

log = logging.getLogger("safemate.detector")

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # server/detect/ → 저장소 맨 위
REPO_MODEL_DIR = os.path.join(_REPO_ROOT, "model", "best_model_seed42")
REPO_MODEL_NAME = "m4b-klue-roberta-s42"
ENV_MODEL_DIR = os.environ.get("SAFEMATE_MODEL_DIR", "").strip()
MODEL_NAME = os.environ.get("SAFEMATE_MODEL_NAME", "").strip()  # 응답의 model 칸. 비우면 아래 규칙


def _is_lfs_pointer(folder: str) -> bool:
    """git lfs 가 없으면 model.safetensors 가 135바이트 안내 파일로 받아진다"""
    f = os.path.join(folder, "model.safetensors")
    return os.path.exists(f) and os.path.getsize(f) < 10_000


def _resolve_model_dir() -> tuple[str, str]:
    """(쓸 폴더, 못 쓰는 이유)"""
    if ENV_MODEL_DIR:
        return ENV_MODEL_DIR, ""
    if not os.path.isdir(REPO_MODEL_DIR):
        return "", "model/best_model_seed42 폴더가 없음"
    if _is_lfs_pointer(REPO_MODEL_DIR):
        return "", "모델 파일이 Git LFS 안내 파일뿐임 → 저장소 폴더에서 git lfs pull"
    return REPO_MODEL_DIR, ""


MODEL_DIR, _OFF_REASON = _resolve_model_dir()
MAX_LEN = 256
SMISHING_THR = 0.5  # 평가·보고용 임계값 (F1 등). 서비스 판정은 아래 보류 구간을 쓴다.

# ---- 보류(suspicious, 앱의 '주의 필요') 구간: 팀 결정 = 보류 비율 3% ----
# 점수 p 가  p ≥ hi → smishing,  lo ≤ p < hi → suspicious(보류),  p < lo → safe  (모델팀 문서와 같은 경계)
# lo·hi 는 valid 예측에서 0.5 에 가장 가까운(모델이 가장 덜 확신한) 3% 를 덮는 범위로 정한다 (test 는 보지 않는다).
#   python detect/eval/choose_hold_band.py predictions_seed42.csv      → detect/hold_band.json 생성 (작은 파일이라 GitHub에 올려 팀이 같이 쓴다)
# 우선순위: 환경변수 SAFEMATE_HOLD_LO·SAFEMATE_HOLD_HI  >  detect/hold_band.json  >  (없으면) 보류 없음 + 경고
#
# 온도 보정(temperature): 모델팀은 확률을 온도 T 로 보정한 뒤 lo·hi 를 골랐다 (태경 3구간 판정, 채린 모델 검증 7절).
# 같은 값을 쓰려면 서버도 같은 T 로 보정해야 하므로 hold_band.json 에 "temperature" 를 함께 적는다 (없으면 1 = 보정 안 함).
#   지금 값) {"lo": 0.05, "hi": 0.8, "temperature": 1.71} — 태경 3구간 판정, 최종 모델(시드 42) 기준
HOLD_RATE = 0.03
HOLD_BAND_FILE = os.environ.get("SAFEMATE_HOLD_BAND", os.path.join(os.path.dirname(os.path.abspath(__file__)), "hold_band.json"))


def _load_band() -> tuple[tuple[float, float] | None, float]:
    """((lo, hi) 또는 None, 온도 T)"""
    t_env = os.environ.get("SAFEMATE_TEMPERATURE")
    lo, hi = os.environ.get("SAFEMATE_HOLD_LO"), os.environ.get("SAFEMATE_HOLD_HI")
    if lo and hi:
        return (float(lo), float(hi)), float(t_env or 1.0)
    if os.path.exists(HOLD_BAND_FILE):
        import json
        with open(HOLD_BAND_FILE, encoding="utf-8") as f:
            b = json.load(f)
        return (float(b["lo"]), float(b["hi"])), float(t_env or b.get("temperature", 1.0))
    return None, float(t_env or 1.0)


HOLD_BAND, TEMPERATURE = _load_band()

_lock = threading.Lock()
_model = None
_tok = None
_device = "cpu"


def enabled() -> bool:
    return bool(MODEL_DIR)


def name() -> str:
    if not enabled():
        return "mock-rule"
    if MODEL_NAME:
        return MODEL_NAME
    return REPO_MODEL_NAME if MODEL_DIR == REPO_MODEL_DIR else os.path.basename(os.path.normpath(MODEL_DIR))


def load() -> None:
    """서버 시작 때 한 번.
    SAFEMATE_MODEL_DIR 을 직접 정했으면 실패를 그대로 올리고(잘못된 경로를 바로 알게),
    저장소 기본 모델이면 실패해도 mock 규칙으로 계속 돈다."""
    global _model, _tok, _device, MODEL_DIR
    if not enabled():
        log.warning("탐지 모델 없음 (%s) → mock 규칙으로 판정합니다.", _OFF_REASON)
        return
    if _model is not None:
        return
    try:
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer
    except ImportError:
        if ENV_MODEL_DIR:
            raise
        log.warning("torch·transformers 가 없어 mock 규칙으로 판정합니다. pip install -r requirements/model.txt")
        MODEL_DIR = ""
        return

    with _lock:
        if _model is not None:
            return
        # KcBERT·KoELECTRA·KoBERT 노트북이 trust_remote_code=True 로 토크나이저를 불렀으므로 같게 둔다
        _tok = AutoTokenizer.from_pretrained(MODEL_DIR, trust_remote_code=True)
        _model = AutoModelForSequenceClassification.from_pretrained(MODEL_DIR).eval()
        _device = "cuda" if torch.cuda.is_available() else "cpu"
        _model.to(_device)
        log.info("탐지 모델: %s (%s)", MODEL_DIR, _device)
        if HOLD_BAND is None:
            log.warning("보류 구간(lo, hi)이 없어 '주의 필요' 판정이 나오지 않습니다. detect/eval/choose_hold_band.py 로 detect/hold_band.json 을 만드세요.")
        else:
            log.info("보류 구간: %.4f ≤ p ≤ %.4f (valid %.0f%%, 온도 T=%.2f)", HOLD_BAND[0], HOLD_BAND[1], HOLD_RATE * 100, TEMPERATURE)


def score(text: str) -> float:
    import torch

    load()
    enc = _tok(preprocess_for_model(text), truncation=True, max_length=MAX_LEN,
               return_tensors="pt", return_token_type_ids=False).to(_device)
    with torch.no_grad():
        logits = _model(**enc).logits.float()[0]
    return prob_from_logits(float(logits[0]), float(logits[1]))


def prob_from_logits(safe_logit: float, smishing_logit: float, temperature: float | None = None) -> float:
    """두 클래스 softmax 의 스미싱(1번) 확률. 온도 T 로 나눠 보정한다 (T=1 이면 보정 안 한 확률과 같음)."""
    t = TEMPERATURE if temperature is None else temperature
    z = (smishing_logit - safe_logit) / t
    return 1 / (1 + math.exp(-z)) if z >= 0 else math.exp(z) / (1 + math.exp(z))


def hold_band() -> dict | None:
    if HOLD_BAND is None:
        return None
    return {"rate": HOLD_RATE, "lo": HOLD_BAND[0], "hi": HOLD_BAND[1], "temperature": TEMPERATURE}


def to_response(p: float, band: tuple[float, float] | None = None) -> DetectResponse:
    band = band or HOLD_BAND
    if band is None:  # 보류 구간을 아직 안 정했으면 0.5 로만 나눈다
        verdict = "smishing" if p >= SMISHING_THR else "safe"
    else:
        lo, hi = band
        verdict = "smishing" if p >= hi else "suspicious" if p >= lo else "safe"
    level = {"smishing": "high", "suspicious": "medium", "safe": "low"}[verdict]
    return DetectResponse(verdict=verdict, score=round(p, 4), level=level, model=name())


def detect(text: str, sender: str = "") -> DetectResponse:
    # 학습 입력은 문자 본문(text)뿐이었다. 발신번호(sender)는 모델에 넣지 않는다.
    if not enabled():
        return mock_logic.detect(text, sender)
    return to_response(score(text))
