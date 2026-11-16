"""탐지 모델 입력 전처리 (학습 데이터의 text 열과 같은 형태로 만든다)

privacy.py 와는 목적이 다르다. 둘을 섞지 말 것.
- privacy.mask_text      : /collect 로 저장할 때 개인정보를 가리는 용도 (도메인 유지, [전화번호] 등)
- preprocess_for_model   : /detect 에서 모델에 넣기 직전, 학습 때 입력 형태에 맞추는 용도 ([URL], [PHONE])

⚠ 학습 노트북(M4b·M5·M6·M7·힌트 제거 실험)은 kor_smishing_model_ready.csv 의 text 열을 '그대로' 쓴다.
  raw → text 로 바꾼 마스킹 함수 원본은 노트북에 없어서, 아래 규칙은 노트북에서 확인된 토큰
  ([URL], [PHONE])에 맞춘 추정이다. 데이터를 받으면 반드시 아래로 일치율을 확인하고 규칙을 고친다.
      python detect/eval/check_preprocess.py kor_smishing_model_ready.csv
  원본 마스킹 함수를 받으면 이 파일의 preprocess_for_model 안을 그 코드로 통째로 바꾸면 된다.
"""
import re

# 1) URL: http(s)://, www., 단축 URL·국내 도메인(점 + 영문 TLD, 뒤에 경로가 올 수 있음)
URL_RE = re.compile(
    r"(?:https?://|www\.)[^\s<>\"'ㄱ-힣]+"
    r"|(?<![\w@.])[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.(?:com|net|org|kr|co|me|ly|gl|io|xyz|top|cc|info|link|site|shop|app)"
    r"(?:/[^\s<>\"'ㄱ-힣]*)?(?![A-Za-z0-9])",
    re.ASCII | re.IGNORECASE,
)

# 2) 전화번호: 휴대폰·지역번호·대표번호(15xx 등)·+82
PHONE_RE = re.compile(
    r"(?<!\d)(?:\+82[-.\s]?)?"
    r"(?:0\d{1,2}[-.\s)]?\d{3,4}[-.\s]?\d{4}|1[5-9]\d{2}[-.\s]?\d{4})"
    r"(?!\d)",
    re.ASCII,
)


def preprocess_for_model(text: str) -> str:
    """모델 입력용. 학습 때와 같은 순서(URL → PHONE)로 치환한다. 발신 태그([Web발신] 등)는 학습 text에 남아 있으므로 그대로 둔다."""
    t = URL_RE.sub("[URL]", text)
    t = PHONE_RE.sub("[PHONE]", t)
    return t
