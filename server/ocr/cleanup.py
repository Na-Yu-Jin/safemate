"""OCR 이 읽은 글자 덩어리를 '문자 내용'으로 정리한다 — 엔진(EasyOCR·Google)과 상관없이 같은 처리.

  1) 확신이 너무 낮은 덩어리 버리기 (MIN_CONF)
  2) 같은 높이의 덩어리를 한 줄로 묶기
  3) 상태 표시줄·메신저 UI 글자(시간, 배터리, '문자 메시지') 버리기
     (OCR 이 틀리게 읽은 것도: '문자 어시지 SMS', '2024년 11원 1일 오후 8,47' — 실제 캡처 100장 평가 11/30)
  4) 화면 위쪽 발신번호 줄(전화번호, '114' 같은 대표번호, iMessage 이메일)은 발신번호로 따로 빼기
  5) 링크를 OCR 이 자주 틀리는 부분 고치기 (fix_urls)
  6) 줄 끝에서 잘린 링크 이어 붙이기 (join_url_lines)
"""
from __future__ import annotations

import re
import statistics
from dataclasses import dataclass

MIN_CONF = 0.25   # 이보다 확신이 낮은 글자 덩어리는 버린다

# 메신저 캡처에 같이 찍히는 시간·상태 표시·입력창 (문자 내용이 아님). 줄 전체가 이것이면 버린다.
_DATE = r"(\d{4}년\s?)?\d{1,2}월\s?\d{1,2}일(\s?\(?[월화수목금토일]\)?(요일)?)?"
NOISE = [
    re.compile(rf"^((오늘|어제|{_DATE})\s?)?(오전|오후)?\s?\d{{1,2}}[:;.]\d{{2}}$"),       # 오늘 오후 2:41, 2026년 11월 3일 (월) 오후 2:41
    re.compile(rf"^{_DATE}$"),                                                     # 날짜 구분선만 있는 줄 (본문 속 날짜는 그대로)
    re.compile(r"^\d{4}\.\s?\d{1,2}\.\s?\d{1,2}\.?$"),                                # 사진 타임스탬프 2026.11.03
    re.compile(r"^\d{1,3}$"),                                                      # 상태 표시줄 숫자 (배터리 등)
    re.compile(r"^(LTE|5G|4G|KT|SKT|LG\s?U\+)?\s?\d{1,3}\s?%$", re.I),
    re.compile(r"^(LTE|5G|4G|KT|SKT|LG\s?U\+)$", re.I),
    re.compile(r"^((문자|텍스트)\s?메시지|iMessage)(\s*[·•・.]?\s*(SMS|MMS|RCS))?$", re.I),   # 문자 메시지 · SMS
    re.compile(r"^(메시지|메시지 입력|채팅|SMS|MMS)$", re.I),
]
STATUS_TOKEN = re.compile(r"^(\d{1,2}[:;.]\d{2}|\d{1,3}%|LTE|5G|4G|KT|SKT|LG|U\+|Wi-?Fi)$", re.I)

# OCR 이 화면 글자를 틀리게 읽으면 위 규칙을 빠져나가 문자 내용에 섞인다 (실제 캡처 100장 평가, 11/30).
#   '문자 메시지 · SMS'        → '문자 어시지 SMS', '모자 메시지 . SMS', '문자 메시지 SMVS', '문자 메시지 SMS 0'
#   '2024년 11월 1일 오후 8:47' → '2024년 11원 1일 오후 8,47', '2023년 101 5입 오전 11.54', '11원 9일 (원) 오후 720'
# 섞인 글자만으로 판정 점수가 크게 올라갔으므로(같은 문자 0.02 → 0.98), 글자가 조금 달라도 같은 줄로 알아본다.
_LABEL = "문자메시지"
_LABEL_TAIL = re.compile(r"^[A-Za-z0-9]{2,5}$")                       # SMS · MMS · RCS 와 그 오독(SMVS 등)
_TIME_TAIL = r"[오모][가-힣\d]\s?\d{1,2}\s?[:;.,*]?\s?\d{2,3}$"        # 오후 8:47 · 오무 5,57 · 오후 720
FUZZY_DATETIME = [
    re.compile(rf"^(19|20)\d{{2}}\s?년\s?[\d가-힣\s]{{2,12}}(\(.\)\s?)?{_TIME_TAIL}"),   # 연도로 시작하는 날짜 구분선
    re.compile(rf"^\d{{1,2}}\s?[가-힣]\s?\d{{1,2}}\s?[가-힣]\s?\(.\)\s?{_TIME_TAIL}"),  # 11원 9일 (원) 오후 720
    re.compile(rf"^\(?(오늘|어제)\)?\s?{_TIME_TAIL}"),                                  # (오늘) 오전 12:37
]
_NO_TEXT = re.compile(r"^[^0-9A-Za-z가-힣]+$")                         # '< (' 처럼 글자·숫자가 하나도 없는 줄 (뒤로 가기 화살표 등)
# 틀리게 읽힌 상태 표시줄: '2:15B 78', '2:12[ LTE 79', '"II 56 7', '5G (9'. 캡처의 첫 줄일 때만 본다 (is_status_bar).
_BAR_TIME = re.compile(r"^\d{1,2}[:;.,]\d{2}.?$")                      # 2:15 · 2.06B · 2:12[
_BAR_NET = re.compile(r"^(LTE|5G|56|4G|3G|KT|SKT|LG|U\+|Wi-?Fi)$", re.I)  # 56 = 5G 를 틀리게 읽은 것
_BAR_ETC = re.compile(r"^(\(?[0-9A-Z]{1,3}\)?%?|[\"'|Il.;:]{1,4})$")     # 배터리 숫자 '78' '(9', 신호 막대 '"II'


def is_status_bar(line: str) -> bool:
    """캡처 첫 줄이 상태 표시줄(시계·통신사·배터리)을 읽은 것이면 True. 글자가 틀려도 모양으로 알아본다."""
    tokens = line.split()
    if not 1 <= len(tokens) <= 5:
        return False
    if not any(_BAR_TIME.match(t) or _BAR_NET.match(t) for t in tokens):
        return False
    return all(_BAR_TIME.match(t) or _BAR_NET.match(t) or _BAR_ETC.match(t) for t in tokens)


def is_label(line: str) -> bool:
    """'문자 메시지 · SMS' 를 틀리게 읽은 줄이면 True (한글 5자 중 3자 이상이 제자리에 있고, 뒤가 SMS 류일 때)"""
    parts = re.sub(r"[·•・.,]", " ", line).split()
    hangul = "".join(p for p in parts if re.fullmatch(r"[가-힣]+", p))
    rest = [p for p in parts if not re.fullmatch(r"[가-힣]+", p)]
    if len(hangul) != 5 or sum(a == b for a, b in zip(hangul, _LABEL)) < 3:
        return False
    # 뒤에 붙는 것은 SMS 류 하나, 그리고 입력창의 마이크 아이콘을 읽은 한 글자('0')까지
    return 1 <= len(rest) <= 2 and bool(_LABEL_TAIL.match(rest[0])) and all(len(p) <= 5 for p in rest)


def is_noise(line: str) -> bool:
    """시간·배터리·통신사 표시만 있는 상태 표시줄이나 메신저 UI 글자면 True"""
    if any(p.match(line) for p in NOISE):
        return True
    if _NO_TEXT.match(line) or is_label(line) or any(p.match(line) for p in FUZZY_DATETIME):
        return True
    tokens = line.split()
    return bool(tokens) and all(STATUS_TOKEN.match(t) for t in tokens)


# 화면 위쪽(상단 25%)의 대화 상대 줄은 발신번호로 본다. 아이폰은 끝에 '>' 가 붙는다 ('+82 10-1234-5678 >').
PHONE_LINE = re.compile(r"^\+?[\d\s()-]{8,20}$|^\[?(국제발신|국외발신)\]?\s?[\d+\s-]{8,20}$")
SERVICE_NUMBER = re.compile(r"^1(?!00$)\d{2}$")                     # 114, 118 같은 세 자리 대표번호 (배터리 100 은 제외)
EMAIL_LINE = re.compile(r"^[\w.+-]+@[\w-]+(\.[\w-]+)+$")             # iMessage 발신자
# 번호 오른쪽의 회색 '>' 표시. OCR 이 > › ) l I | 로 읽기도 한다 (l·I·| 와 ')' 는 띄어 쓴 경우만 지운다)
_CHEVRON = re.compile(r"(\s*[>›〉»]+|\s+[)lI|/\\])\s*$")


def sender_from(line: str) -> str | None:
    """화면 위쪽 한 줄이 발신자(번호·대표번호·이메일)면 그 값을, 아니면 None"""
    t = _CHEVRON.sub("", line).strip()
    if PHONE_LINE.match(t) or SERVICE_NUMBER.match(t) or EMAIL_LINE.match(t):
        return t
    return None


# 링크 끝(최상위 도메인). OCR 이 점을 공백·쉼표로 읽은 'sw run' 을 'sw.run' 으로 되돌릴 때 쓴다.
# STRONG: 일반 문장에 단어로 잘 안 나오는 것 → '이름 공백 도메인끝' 이면 고친다.
TLDS = ("com|kr|net|org|xyz|top|ly|me|io|cc|info|site|shop|link|app|co|biz|online|click|vip|icu|cn|ru"
        "|tk|ml|ga|cf|gq|pw|ws|tv|jp|uk|de|fr|eu|vn|hk|tw|sg|ph|th|cyou|buzz|wiki|lol|asia|kim|xin|bond|sbs|cfd")
# WORDY: 영어 단어와 같은 것(run, it, to …) → 'go to school' 을 망치지 않게, 바로 뒤에 '/' 나 '/'를 잘못 읽은
# l·I·1 이 붙어 있을 때만 고친다 ('sw runlu' → 'sw.run/u', 'linkr itl' → 'linkr.it/').
WORDY_TLDS = "run|it|la|to|in|so|be|us|am|at|is|do|go|gg|ai|sh|fun|one|pro|live|life|store|today|club|page|work|win|men|art|zone"
ALL_TLDS = f"{TLDS}|{WORDY_TLDS}"


def fix_urls(line: str) -> str:
    """밑줄 친 링크를 OCR이 자주 틀리게 읽는 부분을 고친다. 판별에는 도메인이 중요하다.
    예) 'httpllhanbit-dlvr XyzlkZRX' → 'http://hanbit-dlvr.xyz/kZRX'"""
    if not re.search(rf"h[itf]{{2}}ps?|www|[a-z0-9-]{{2,}}[\s.,]+({ALL_TLDS})", line, re.I):
        return line
    # '://' 자리는 최대 2글자만 본다 (3글자까지 보면 'https://lifelong' 의 l 까지 먹어 도메인이 바뀐다)
    # 'http' 의 t 를 i·f 로 읽은 것('hitps'), ':' 를 s 로 읽은 것('httpssll') 도 고친다 (채린님 캡처 11/17)
    out = re.sub(r"\b(h[itf]{2}ps?)\s*[:;.s]?\s*[/\\lI1|]{1,2}\s*",
                 lambda m: ("https" if m.group(1).lower().endswith("s") else "http") + "://", line, flags=re.I)
    dot = lambda m: f"{m.group(1)}.{m.group(2).lower()}"  # noqa: E731
    # 'https://q wooricard.com' → 'https://q.wooricard.com' (서브도메인 뒤 점을 공백으로 읽음. 앞에 https:// 가 있을 때만)
    out = re.sub(rf"(https?://[a-z0-9]+(?:-[a-z0-9]+)*)[\s,]+(?=[a-z0-9-]+\.(?:{ALL_TLDS})\b)", r"\1.", out, flags=re.I)
    out = re.sub(rf"([a-z0-9-]{{2,}})[\s,]+({TLDS})(?=[lI|/1\s]|$)", dot, out, flags=re.I)
    out = re.sub(rf"([a-z0-9-]{{2,}})[\s,]+({WORDY_TLDS})(?=/|[lI|1](?=[A-Za-z0-9]|$))", dot, out, flags=re.I)
    # 앞에 http:// 나 www. 가 있으면 확실한 링크 → 뒤에 '/' 가 없어도 고친다 ('https://vo la' → 'https://vo.la')
    out = re.sub(rf"((?:https?://|www\.)[a-z0-9-]{{2,}})[\s,]+({WORDY_TLDS})\b", dot, out, flags=re.I)
    out = re.sub(rf"\.({ALL_TLDS})[lI|\\](?=\w|$)", lambda m: f".{m.group(1).lower()}/", out, flags=re.I)
    return out


# 문자 앱은 긴 링크를 줄 끝에서 그냥 끊어 다음 줄로 넘긴다 (예: 'wsd.cjt' / 'hemaaj.com/8trhvv').
# 줄 끝이 링크 조각이고 다음 줄이 영문·숫자로 시작하면 공백 없이 이어 붙여 도메인이 끊기지 않게 한다.
URL_TAIL = re.compile(r"(?:https?://|www\.|[a-z0-9-]+\.)[a-z0-9./:?=&%#_~-]*$|(?:https?://|www\.)$", re.I)
URL_HEAD = re.compile(r"^(?:\.[a-z]|[a-z0-9])[a-z0-9./?=&%#_~-]*", re.I)  # '.icu' 처럼 점으로 시작하는 꼬리도


def join_url_lines(lines: list[str]) -> list[str]:
    out: list[str] = []
    for line in lines:
        prev = out[-1] if out else ""
        last = prev.split(" ")[-1] if prev else ""
        head = URL_HEAD.match(line)
        if last and URL_TAIL.search(last) and head and not re.search(r"[가-힣]", head.group(0)):
            # 다음 줄 첫 덩어리가 도메인·경로처럼 보일 때만 (일반 영단어 줄과 섞이지 않게)
            first = line.split(" ")[0]
            if re.search(r"[./]|\d", first) or re.search(r"[./-]$|://$", last):
                # 'https://q' / 'wooricard.com/…' 처럼 짧은 서브도메인 뒤 점에서 끊긴 줄은 점을 살려 잇는다 (채린님 캡처)
                sub_cut = re.fullmatch(r"https?://[a-z0-9]{1,6}", last, re.I) and re.match(rf"[a-z0-9-]+\.(?:{ALL_TLDS})\b", first, re.I)
                out[-1] = prev + ("." if sub_cut else "") + line
                continue
        out.append(line)
    return out


@dataclass
class OcrResult:
    text: str
    confidence: float
    engine: str
    sender: str | None = None


def group_lines(boxes: list[tuple[float, float, float, str, float]]) -> list[list[tuple]]:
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


PHONE_SHAPE = 1.8  # 세로/가로 비율이 이 이상이면 휴대폰 화면 전체 캡처로 본다 (아이폰 2556/1179 = 2.17)


def assemble(boxes: list[tuple[float, float, float, str, float]], height: float, engine: str,
             join_links: bool = True, width: float | None = None) -> OcrResult:
    """(x, y중심, 높이, 글자, 확신) 덩어리 → 정리된 문자, 평균 확신, 발신번호

    캡처는 화면 전체일 수도, 말풍선만 잘라 낸 것일 수도 있다.
    잘라 낸 캡처에는 발신자 줄이 없으므로, 첫 줄이 번호뿐인 본문('1588-0000')을 발신번호로 빼 버리지 않게
    '화면 전체로 보일 때'(휴대폰 비율이거나 위에 상태 표시줄 글자가 있었을 때)만 발신번호를 찾는다."""
    kept = [b for b in boxes if b[4] >= MIN_CONF]
    lines, sender, confs = [], None, []
    full_screen = width is None or height / max(width, 1) >= PHONE_SHAPE
    seen_status = False
    for line in group_lines(kept):
        text = " ".join(b[3].strip() for b in line).strip()
        if not text:
            continue
        if not lines and sender is None and is_status_bar(text):
            seen_status = True   # 캡처 첫 줄의 상태 표시줄(시계·통신사·배터리)은 '2.07B 81' 처럼 틀리게 읽혀도 모양으로 지운다
            continue
        header = full_screen or (seen_status and not lines)  # 잘라 낸 캡처라도 상태 표시줄 바로 밑이면 발신자 줄
        if header and (sender is None or not lines) and line[0][1] < height * 0.25 and (s := sender_from(text)):
            # 노이즈 검사보다 먼저 ('114' 가 상태 표시줄 숫자로 지워지지 않게). 화면 위쪽 번호 줄은 본문에 넣지 않는다.
            # 뒤로 가기 배지 숫자를 먼저 발신번호로 잡았더라도 더 긴 번호가 나오면 그쪽이 발신번호다.
            if sender is None or len(re.sub(r"\D", "", s)) > len(re.sub(r"\D", "", sender)):
                sender = s
            continue
        if is_noise(text):
            seen_status = True
            continue
        lines.append(fix_urls(text))
        confs += [b[4] for b in line]
    if join_links:
        lines = [fix_urls(x) for x in join_url_lines(lines)]
    conf = statistics.mean(confs) if confs else 0.0
    return OcrResult(text="\n".join(lines), confidence=round(conf, 3), engine=engine, sender=sender)
