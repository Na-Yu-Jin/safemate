"""캡처 이미지 → 글자 덩어리. 엔진 고르기, 이미지 손질, 흐린 부분 다시 읽기.

엔진은 환경변수 OCR_ENGINE 으로 고른다.
- easyocr (기본): 노트북 CPU 에서 무료로 돈다. 처음 한 번 한국어 모델(약 100MB)을 자동으로 받는다.
                  설치: pip install -r requirements/ocr.txt  (server 폴더에서)
- google:         Google Cloud Vision API. API 키가 필요하다 (월 1,000건 무료). GOOGLE_VISION_API_KEY 환경변수.
                  캡처가 구글 서버로 나가므로 쓰면 앱 설정 화면의 '보내는 것' 설명도 바꿔야 한다.
- mock:           OCR 없이 예시 문자를 돌려준다 (앱 화면만 확인할 때).
easyocr 가 설치돼 있지 않으면 자동으로 mock 으로 동작하고 서버 시작 로그에 알려 준다.

캡처 이미지는 메모리에서만 읽고 디스크에 저장하지 않는다.
"""
from __future__ import annotations

import base64
import io
import json
import logging
import os
import statistics
import urllib.request

from .cleanup import MIN_CONF, OcrResult, assemble

log = logging.getLogger("safemate.ocr")

MAX_SIDE = 2600   # 이보다 길면 줄인다 (아이폰 캡처 2556px 은 원본 그대로 읽는다. 줄이면 작은 글자를 놓친다)
MIN_WIDTH = 900   # 이보다 좁으면(메신저로 받아 줄어든 캡처) 2배로 키워 읽는다
RETRY_CONF = 0.6  # 이보다 낮은 덩어리는 크게 키우고 대비를 높여 한 번 더 읽고, 더 확신하는 쪽을 쓴다

# 정확도 개선 단계를 켜고 끄는 스위치 (ocr/eval/ocr_batch.py --compare/--ablate 로 같은 사진에서 비교한다)
# 기본값은 채린님 실제 캡처 20장 측정(11/16)으로 정했다: keep_resolution·retry_low 를 켜면 링크 정확 4/9 → 2/9,
# CER 0.134 → 0.158 로 나빠져서 끈다. join_url_lines 는 글자 규칙이라 손해가 없어 켠다. dark_invert 는 다크 분해 전이라 유지.
DEFAULT_OPTS = {"keep_resolution": False, "dark_invert": True, "retry_low": False, "join_url_lines": True}
BASELINE_OPTS = {"keep_resolution": False, "dark_invert": False, "retry_low": False, "join_url_lines": False}


def _engine_name() -> str:
    name = os.environ.get("OCR_ENGINE", "easyocr").lower()
    if name == "easyocr":
        try:
            import easyocr  # noqa: F401
        except ImportError:
            log.warning("easyocr 가 설치되지 않아 OCR을 mock 으로 동작합니다. pip install -r requirements/ocr.txt")
            return "mock"
    if name == "google" and not os.environ.get("GOOGLE_VISION_API_KEY"):
        log.warning("GOOGLE_VISION_API_KEY 가 없어 OCR을 mock 으로 동작합니다.")
        return "mock"
    return name


ENGINE = _engine_name()
_reader = None


def _load_image(data: bytes, opts: dict):
    """이미지를 읽어 크기를 맞추고, 다크 모드(검은 바탕 흰 글자)면 밝은 바탕으로 뒤집는다."""
    import numpy as np
    from PIL import Image, ImageOps, ImageStat

    img = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
    if opts["keep_resolution"]:
        scale = min(1.0, MAX_SIDE / max(img.size))
        if img.width < MIN_WIDTH:
            scale = 2.0
    else:  # 예전 방식: 긴 변 1600 으로 줄임
        scale = min(1.0, 1600 / max(img.size))
    if scale != 1:
        img = img.resize((round(img.width * scale), round(img.height * scale)), Image.LANCZOS)
    if opts["dark_invert"] and ImageStat.Stat(img.convert("L")).mean[0] < 100:
        img = ImageOps.invert(img)
    return np.asarray(img)


def _join(boxes, height: float, opts: dict, width: float | None = None) -> OcrResult:
    return assemble(boxes, height, ENGINE, join_links=opts["join_url_lines"], width=width)


def _reread(arr, pts) -> tuple[str, float] | None:
    """확신이 낮은 덩어리만 잘라서 3배로 키우고 흑백·대비를 높여 다시 읽는다."""
    import numpy as np
    from PIL import Image, ImageOps

    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    pad = max(4, int((max(ys) - min(ys)) * 0.25))
    x0, y0 = max(0, int(min(xs)) - pad), max(0, int(min(ys)) - pad)
    x1, y1 = min(arr.shape[1], int(max(xs)) + pad), min(arr.shape[0], int(max(ys)) + pad)
    if x1 - x0 < 4 or y1 - y0 < 4:
        return None
    crop = Image.fromarray(arr[y0:y1, x0:x1]).convert("L")
    crop = ImageOps.autocontrast(crop.resize((crop.width * 3, crop.height * 3), Image.LANCZOS))
    res = _reader.recognize(np.asarray(crop), detail=1)
    if not res:
        return None
    text = " ".join(r[1] for r in res).strip()
    conf = statistics.mean(float(r[2]) for r in res)
    return (text, conf) if text else None


def _easyocr(data: bytes, opts: dict) -> OcrResult:
    global _reader
    import easyocr

    if _reader is None:
        log.info("EasyOCR 한국어 모델을 불러오는 중 (처음 한 번은 다운로드로 1~2분 걸려요)")
        _reader = easyocr.Reader(["ko", "en"], gpu=False, verbose=False)
    arr = _load_image(data, opts)
    boxes = []
    for pts, text, conf in _reader.readtext(arr, detail=1, paragraph=False):
        conf = float(conf)
        if opts["retry_low"] and MIN_CONF * 0.6 <= conf < RETRY_CONF:
            again = _reread(arr, pts)
            if again and again[1] > conf:
                text, conf = again
        ys = [p[1] for p in pts]
        boxes.append((min(p[0] for p in pts), (min(ys) + max(ys)) / 2, max(ys) - min(ys), text, conf))
    return _join(boxes, arr.shape[0], opts, arr.shape[1])


def _google(data: bytes, opts: dict) -> OcrResult:
    key = os.environ["GOOGLE_VISION_API_KEY"]
    body = json.dumps({"requests": [{
        "image": {"content": base64.b64encode(data).decode()},
        "features": [{"type": "TEXT_DETECTION"}],
        "imageContext": {"languageHints": ["ko", "en"]},
    }]}).encode()
    req = urllib.request.Request(
        f"https://vision.googleapis.com/v1/images:annotate?key={key}", data=body,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        res = json.load(r)["responses"][0]
    if "error" in res:
        raise RuntimeError(res["error"].get("message", "Vision API 오류"))
    words = res.get("textAnnotations", [])[1:]  # [0]은 전체 글자
    from PIL import Image
    width, height = Image.open(io.BytesIO(data)).size
    boxes = []
    for w in words:
        v = w["boundingPoly"]["vertices"]
        ys = [p.get("y", 0) for p in v]
        # Vision 은 글자별 신뢰도를 주지 않아 0.9 로 둔다 (신뢰도 비교는 EasyOCR 끼리만 의미 있음)
        boxes.append((min(p.get("x", 0) for p in v), (min(ys) + max(ys)) / 2, max(ys) - min(ys), w["description"], 0.9))
    return _join(boxes, height, opts, width)


SAMPLE = ("[Web발신]\n[한빛택배] 고객님의 택배가 주소지 불일치로 보관 중입니다. "
          "아래 링크에서 주소를 수정해 주세요.\nhttp://hanbit-dlvr.xyz/k2Rx")


def read_text(data: bytes, opts: dict | None = None) -> OcrResult:
    opts = {**DEFAULT_OPTS, **(opts or {})}
    if ENGINE == "easyocr":
        return _easyocr(data, opts)
    if ENGINE == "google":
        return _google(data, opts)
    return OcrResult(text=SAMPLE, confidence=0.92, engine="mock")
