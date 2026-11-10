"""캡처 이미지에서 문자 글자를 읽는 OCR.

엔진은 환경변수 OCR_ENGINE 으로 고른다.
- easyocr (기본): 노트북에서 무료로 돌아간다. 처음 한 번 한국어 모델(약 100MB)을 자동으로 받는다.
                  설치: pip install -r requirements-ocr.txt
- google:         Google Cloud Vision. 정확도가 가장 좋지만 API 키가 필요하다 (월 1,000건 무료).
                  GOOGLE_VISION_API_KEY 환경변수에 키를 넣는다.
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
import re
import statistics
import urllib.request
from dataclasses import dataclass

log = logging.getLogger("safemate.ocr")

MAX_SIDE = 1600  # 긴 변을 이 크기로 줄여서 읽는다 (아이폰 캡처는 2556px 이라 느림)
MIN_CONF = 0.25  # 이보다 확신이 낮은 글자 덩어리는 버린다

# 메신저 캡처에 같이 찍히는 시간·상태 표시·입력창 (문자 내용이 아님). 줄 전체가 이것이면 버린다.
NOISE = [
    re.compile(r"^((오늘|어제|\d{1,2}월\s?\d{1,2}일(\s?\(?[월화수목금토일]\)?(요일)?)?)\s?)?(오전|오후)?\s?\d{1,2}[:;.]\d{2}$"),
    re.compile(r"^(LTE|5G|4G|KT|SKT|LG\s?U\+)?\s?\d{1,3}\s?%$", re.I),
    re.compile(r"^(LTE|5G|4G|KT|SKT|LG\s?U\+)$", re.I),
    re.compile(r"^(문자\s?메시지|텍스트\s?메시지|iMessage|메시지|메시지 입력|채팅|SMS|MMS)$", re.I),
]
STATUS_TOKEN = re.compile(r"^(\d{1,2}[:;.]\d{2}|\d{1,3}%|LTE|5G|4G|KT|SKT|LG|U\+|Wi-?Fi)$", re.I)


def is_noise(line: str) -> bool:
    """시간·배터리·통신사 표시만 있는 상태 표시줄이나 메신저 UI 글자면 True"""
    if any(p.match(line) for p in NOISE):
        return True
    tokens = line.split()
    return bool(tokens) and all(STATUS_TOKEN.match(t) for t in tokens)


# 화면 위쪽(상단 25%)에 전화번호만 있는 줄은 대화 상대(발신번호)로 본다
PHONE_LINE = re.compile(r"^\+?[\d\s()-]{8,20}$|^\[?(국제발신|국외발신)\]?\s?[\d+\s-]{8,20}$")

TLDS = "com|kr|net|org|xyz|top|ly|me|io|cc|info|site|shop|link|app|co|biz|online|click|vip|icu|cn|ru"


def fix_urls(line: str) -> str:
    """밑줄 친 링크를 OCR이 자주 틀리게 읽는 부분을 고친다. 판별에는 도메인이 중요하다.
    예) 'httpllhanbit-dlvr XyzlkZRX' → 'http://hanbit-dlvr.xyz/kZRX'"""
    if not re.search(rf"https?|www|[a-z0-9-]{{2,}}[\s.,]+({TLDS})", line, re.I):
        return line
    out = re.sub(r"\b(h[tf]{2}ps?)\s*[:;.]?\s*[/\\lI1|]{1,3}\s*", lambda m: m.group(1).lower().replace("f", "t") + "://", line, flags=re.I)
    out = re.sub(rf"([a-z0-9-]{{2,}})[\s,]+({TLDS})(?=[lI|/1\s]|$)", lambda m: f"{m.group(1)}.{m.group(2).lower()}", out, flags=re.I)
    out = re.sub(rf"\.({TLDS})[lI|\\](?=\w)", lambda m: f".{m.group(1).lower()}/", out, flags=re.I)
    return out


@dataclass
class OcrResult:
    text: str
    confidence: float
    engine: str
    sender: str | None = None


def _engine_name() -> str:
    name = os.environ.get("OCR_ENGINE", "easyocr").lower()
    if name == "easyocr":
        try:
            import easyocr  # noqa: F401
        except ImportError:
            log.warning("easyocr 가 설치되지 않아 OCR을 mock 으로 동작합니다. pip install -r requirements-ocr.txt")
            return "mock"
    if name == "google" and not os.environ.get("GOOGLE_VISION_API_KEY"):
        log.warning("GOOGLE_VISION_API_KEY 가 없어 OCR을 mock 으로 동작합니다.")
        return "mock"
    return name


ENGINE = _engine_name()
_reader = None


def _load_image(data: bytes):
    """이미지를 읽고 너무 크면 줄인다. (numpy 배열, 배율)"""
    import numpy as np
    from PIL import Image, ImageOps

    img = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
    scale = min(1.0, MAX_SIDE / max(img.size))
    if scale < 1:
        img = img.resize((round(img.width * scale), round(img.height * scale)), Image.LANCZOS)
    return np.asarray(img)


def _group_lines(boxes: list[tuple[float, float, float, str, float]]) -> list[list[tuple]]:
    """(x, y중심, 높이, 글자, 확신) 목록을 줄 단위로 묶는다. 위→아래, 왼→오 순서."""
    if not boxes:
        return []
    tol = statistics.median(b[2] for b in boxes) * 0.6
    lines: list[list[tuple]] = []
    for b in sorted(boxes, key=lambda b: b[1]):
        if lines and abs(statistics.mean(x[1] for x in lines[-1]) - b[1]) <= tol:
            lines[-1].append(b)
        else:
            lines.append([b])
    return [sorted(line, key=lambda b: b[0]) for line in lines]


def _join(boxes: list[tuple[float, float, float, str, float]], height: float) -> OcrResult:
    kept = [b for b in boxes if b[4] >= MIN_CONF]
    lines, sender, confs = [], None, []
    for line in _group_lines(kept):
        text = " ".join(b[3].strip() for b in line).strip()
        if not text or is_noise(text):
            continue
        if sender is None and line[0][1] < height * 0.25 and PHONE_LINE.match(text):
            sender = text
            continue
        lines.append(fix_urls(text))
        confs += [b[4] for b in line]
    conf = statistics.mean(confs) if confs else 0.0
    return OcrResult(text="\n".join(lines), confidence=round(conf, 3), engine=ENGINE, sender=sender)


def _easyocr(data: bytes) -> OcrResult:
    global _reader
    import easyocr

    if _reader is None:
        log.info("EasyOCR 한국어 모델을 불러오는 중 (처음 한 번은 다운로드로 1~2분 걸려요)")
        _reader = easyocr.Reader(["ko", "en"], gpu=False, verbose=False)
    arr = _load_image(data)
    boxes = []
    for pts, text, conf in _reader.readtext(arr, detail=1, paragraph=False):
        ys = [p[1] for p in pts]
        boxes.append((min(p[0] for p in pts), (min(ys) + max(ys)) / 2, max(ys) - min(ys), text, float(conf)))
    return _join(boxes, arr.shape[0])


def _google(data: bytes) -> OcrResult:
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
    height = Image.open(io.BytesIO(data)).height
    boxes = []
    for w in words:
        v = w["boundingPoly"]["vertices"]
        ys = [p.get("y", 0) for p in v]
        boxes.append((min(p.get("x", 0) for p in v), (min(ys) + max(ys)) / 2, max(ys) - min(ys), w["description"], 0.9))
    return _join(boxes, height)


SAMPLE = ("[Web발신]\n[한빛택배] 고객님의 택배가 주소지 불일치로 보관 중입니다. "
          "아래 링크에서 주소를 수정해 주세요.\nhttp://hanbit-dlvr.xyz/k2Rx")


def read_text(data: bytes) -> OcrResult:
    if ENGINE == "easyocr":
        return _easyocr(data)
    if ENGINE == "google":
        return _google(data)
    return OcrResult(text=SAMPLE, confidence=0.92, engine="mock")
