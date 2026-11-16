"""SafeMate OCR — 문자 캡처 이미지에서 글자를 읽는다.

    import ocr
    r = ocr.read_text(image_bytes)   # → OcrResult(text, confidence, engine, sender)
    ocr.ENGINE                       # 'easyocr' / 'google' / 'mock'

폴더 구성은 ocr/README.md 참고.
"""
from .cleanup import OcrResult, fix_urls, is_noise, join_url_lines
from .engine import BASELINE_OPTS, DEFAULT_OPTS, ENGINE, read_text

__all__ = ["read_text", "OcrResult", "ENGINE", "DEFAULT_OPTS", "BASELINE_OPTS", "fix_urls", "is_noise", "join_url_lines"]
