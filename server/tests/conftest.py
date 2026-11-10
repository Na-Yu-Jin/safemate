import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("OCR_ENGINE", "mock")  # 테스트는 빠르게: 실제 OCR은 test_ocr_real 에서만
