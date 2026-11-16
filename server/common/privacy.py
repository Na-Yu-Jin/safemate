"""문자에서 개인정보를 가리는 규칙. mobile/src/lib/mask.ts 와 같은 규칙이다.

서비스 개선용 데이터는 앱에서 한 번 가린 뒤 오고, 서버에서 저장하기 전에 한 번 더 가린다.
URL은 판별에 중요해서 도메인은 남기고 경로(토큰이 들어 있을 수 있음)만 가린다.
두 파일이 같은 결과를 내는지는 tests/mask_cases.json 으로 확인한다.
"""
import re
from typing import Callable, Union

# 이 말로 끝나면 이름이 아니라 호칭으로 보고 가리지 않는다
NOT_NAMES = [
    "고객", "회원", "사장", "선생", "부모", "아버", "어머", "아버지", "어머니", "할머니", "할아버지",
    "담당자", "관리자", "택배", "기사", "주민", "이용자", "가입자", "주문자", "수령인", "본인", "보호자", "학부모",
    "부장", "과장", "차장", "팀장", "대리", "실장", "원장", "교수", "대표", "형", "누나", "언니", "오빠", "아드", "따",
]

A = re.ASCII  # 자바스크립트 정규식과 같게 \d, \s 를 ASCII 기준으로

Rep = Union[str, Callable[[re.Match], str]]
RULES: list[tuple[str, re.Pattern, Rep]] = [
    ("url", re.compile(
        r"(?<![a-z0-9.-])((?:https?://)?(?:www\.)?[a-z0-9-]+(?:\.[a-z0-9-]+)*\."
        r"(?:com|kr|net|org|xyz|top|ly|me|io|cc|info|site|shop|link|app|co|biz|online|click|vip|icu|cn|ru)(?![a-z0-9-]))"
        r"([/?#][^\s]*)?", re.I | A),
        lambda m: f"{m.group(1)}/[경로]" if m.group(2) and len(m.group(2)) > 1 else m.group(1)),
    ("email", re.compile(r"[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}", re.I | A), "[이메일]"),
    ("rrn", re.compile(r"(?<!\d)\d{6}\s?-\s?[1-8]\d{6}(?!\d)", A), "[주민번호]"),
    ("card", re.compile(r"(?<!\d)\d{4}[- ]\d{4}[- ]\d{4}[- ]\d{4}(?!\d)", A), "[카드번호]"),
    # 대표번호(1588-0000 등)는 업체 번호라 판별에 쓰려고 남긴다
    ("phone", re.compile(r"(?<!\d)(?:\+82[- ]?)?0(?:10|11|16|17|18|19|2|[3-6][1-5]|70)[- .]?\d{3,4}[- .]?\d{4}(?!\d)", A), "[전화번호]"),
    ("code", re.compile(r"((?:인증|승인|확인|보안|비밀)\s?번호|OTP|인증코드)([^\d\n]{0,8})(\d{4,8})", A),
        lambda m: f"{m.group(1)}{m.group(2)}[인증번호]"),
    ("account", re.compile(r"(?<![\d-])\d{2,6}-\d{2,6}-\d{2,8}(?:-\d{1,4})?(?![\d-])|(?<!\d)\d{10,14}(?!\d)", A), "[계좌번호]"),
    ("address", re.compile(r"[가-힣0-9]{1,12}(?:로|길)\s?\d{1,4}(?:-\d{1,4})?(?:번길\s?\d{1,4})?", A), "[주소]"),
    ("name", re.compile(r"([가-힣]{2,4})(\s?)(님|씨)", A),
        lambda m: m.group(0) if any(m.group(1).endswith(t) for t in NOT_NAMES) else f"[이름]{m.group(2)}{m.group(3)}"),
]


def mask_text(text: str) -> tuple[str, dict[str, int]]:
    """개인정보를 가린 문자와, 무엇을 몇 개 가렸는지 돌려준다."""
    counts: dict[str, int] = {}
    out = text
    for key, pattern, rep in RULES:
        def _sub(m: re.Match, key=key, rep=rep) -> str:
            new = rep if isinstance(rep, str) else rep(m)
            if new != m.group(0):
                counts[key] = counts.get(key, 0) + 1
            return new
        out = pattern.sub(_sub, out)
    return out, counts


def sender_type(sender: str, text: str = "") -> str:
    """발신번호는 저장하지 않고 종류만 남긴다."""
    s = re.sub(r"\s", "", sender or "")
    if re.search("국제발신|국외발신", (sender or "") + text) or s.startswith("+") or s.startswith("00"):
        return "international"
    if not s:
        return "none"
    if re.match(r"^01[016789]", s):
        return "mobile"
    if re.match(r"^(15|16|18)\d{2}-?\d{4}$", s, A):
        return "business"
    if re.match(r"^0\d", s, A):
        return "landline"
    return "other"
