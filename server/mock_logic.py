"""모델이 붙기 전까지 쓰는 가짜 로직. mobile/src/lib/mock.ts 와 같은 규칙이다.
각 함수는 담당자가 실제 모델·RAG로 바꿔 끼우는 자리다.
대응 절차(respond)는 data/procedures.json 의 공식 자료 기반 절차 DB를 쓴다."""
import json
import re
from pathlib import Path

from schemas import (
    CallButton, DamageState, DetectResponse, ExplainResponse, Reason, RespondResponse, Source, Step,
)

URL_RE = re.compile(
    r"(https?://|www\.)\S+|\b[a-z0-9-]+\.(com|kr|net|org|xyz|top|ly|me|io|cc|info|site|shop|link|app)(/\S*)?",
    re.I,
)
LURES = ["택배", "배송", "주소", "반송", "미납", "환급", "결제", "승인", "부고", "청첩장", "본인확인", "인증", "계정", "정지", "과태료", "검찰", "건강검진", "보험", "당첨", "쿠폰"]
ACTIONS = ["클릭", "수정", "확인", "설치", "접속", "조회"]
MESSENGER = ["폰 고장", "액정", "톡 줘", "톡으로", "텔레그램", "카톡 추가", "고수익", "리딩방"]


def _has(text: str, words: list[str]) -> list[str]:
    return [w for w in words if w in text]


def detect(text: str, sender: str = "") -> DetectResponse:
    score = 0.1
    if URL_RE.search(text):
        score += 0.45
    score += min(len(_has(text, LURES)) * 0.15, 0.4)
    if _has(text, ACTIONS):
        score += 0.1
    if re.search("국제발신|국외발신", text + (sender or "")):
        score += 0.15
    if _has(text, MESSENGER):
        score += 0.4
    score = min(round(score, 2), 0.99)
    verdict = "smishing" if score >= 0.7 else "suspicious" if score >= 0.45 else "safe"
    level = {"smishing": "high", "suspicious": "medium", "safe": "low"}[verdict]
    return DetectResponse(verdict=verdict, score=score, level=level, model="mock-rule")


DEMO_EXCERPT = "데모 예시 문단이에요. RAG를 연결하면 공식 문서에서 찾아온 문단이 이 자리에 원문 그대로 들어가요."
SRC = {
    "kisa": Source(id="kisa-delivery#1", org="KISA 보호나라", title="택배·배송 사칭 스미싱 주의 안내",
                   url="https://www.boho.or.kr", excerpt=DEMO_EXCERPT, score=0.82),
    "fss": Source(id="fss-smishing#3", org="금융감독원", title="스미싱 피해 예방 및 대응 요령",
                  url="https://www.fss.or.kr", excerpt=DEMO_EXCERPT, score=0.74),
    "fsc": Source(id="fsc-2024-09#2", org="금융위원회", title="보이스피싱·스미싱 예방법과 피해 유형별 대처요령",
                  url="https://www.fsc.go.kr/no040101?cnId=2426", excerpt=DEMO_EXCERPT, score=0.71, published="2024-09-10"),
}


def explain_message(text: str, verdict: str) -> ExplainResponse:
    """user_status 가 없을 때(질문 전, 단계 s0): 문자 자체가 왜 위험한지"""
    if verdict == "safe":
        return ExplainResponse(
            reasons=[
                Reason(title="링크나 전화 연결을 요구하지 않아요", detail="문자 안에 눌러야 할 주소나 연락할 번호가 없어요."),
                Reason(title="개인정보·송금을 요구하지 않아요", detail="인증번호, 계좌, 카드 정보를 묻지 않아요."),
                Reason(title="흔한 안내 문자 형식이에요", detail="공식 알림 문자와 형식이 비슷해요."),
            ],
            sources=[Source(id="kisa-tips#1", org="KISA 보호나라", title="스미싱 예방 수칙", url="https://www.boho.or.kr",
                            excerpt=DEMO_EXCERPT, score=0.64)],
        )
    k, f, g = [SRC["kisa"].id], [SRC["fss"].id], [SRC["fsc"].id]
    reasons: list[Reason] = []
    has_url = bool(URL_RE.search(text))
    if _has(text, ["택배", "배송", "반송"]):
        reasons.append(Reason(title="택배사를 사칭하고 있어요", detail="배송 문제를 핑계로 주소 수정을 요구하는 건 흔한 스미싱 수법이에요.", source_ids=k))
    if _has(text, ["결제", "승인", "미납", "환급"]):
        reasons.append(Reason(title="결제·환급을 핑계로 서두르게 해요", detail="확인하지 않으면 손해를 본다고 느끼게 만들어 링크를 누르게 해요.", source_ids=f))
    if _has(text, ["부고", "청첩장"]):
        reasons.append(Reason(title="지인의 경조사를 사칭해요", detail="부고·청첩장 링크는 악성 앱 설치로 이어지는 경우가 많아요.", source_ids=g))
    if _has(text, MESSENGER):
        reasons.append(Reason(title="가족·지인을 사칭해 대화를 옮기게 해요", detail="다른 메신저로 옮겨 송금이나 개인정보를 요구하는 수법이에요.", source_ids=g))
    if has_url:
        reasons.append(Reason(title="공식 주소가 아닌 링크예요", detail="문자 속 링크가 해당 기관의 공식 도메인과 달라요.", source_ids=k))
    if re.search("국제발신|국외발신", text):
        reasons.append(Reason(title="해외에서 보낸 문자예요", detail="국내 기관이나 택배사는 보통 국제 발신으로 안내하지 않아요.", source_ids=f))
    if has_url:
        reasons.append(Reason(title="앱 설치로 이어질 수 있어요", detail="이런 링크는 악성 앱 설치 파일을 내려받게 하는 경우가 많아요.", source_ids=g))
    if not reasons:
        reasons.append(Reason(title="평소와 다른 요청이 있어요", detail="개인정보나 금전을 요구하면 공식 창구로 직접 확인하세요.", source_ids=f))
    picked = reasons[:3]
    used = {i for r in picked for i in (r.source_ids or [])}
    return ExplainResponse(reasons=picked, sources=[s for s in SRC.values() if s.id in used])


# ---- 대응 절차 DB: data/procedures.json (공식 자료 출처·확인 여부 포함) ----
PROCEDURES = json.loads((Path(__file__).parent / "data" / "procedures.json").read_text(encoding="utf-8"))
STEPS = {s["id"]: Step(**{k: s[k] for k in ("id", "when", "title", "detail", "source")}, url=s.get("url"))
         for s in PROCEDURES["steps"]}


SITUATION_STEPS = {int(k): v["steps"] for k, v in PROCEDURES["situations"].items()}
PRIORITY: list[int] = PROCEDURES["priority"]  # 여러 상황이 겹칠 때 안내 순서 (급한 것부터)


def _yes(a: str) -> bool:  # '모르겠어요'는 안전하게 '예'로 본다
    return a in ("yes", "unknown")


def _label(a: str, name: str) -> str:
    return f"{name}?" if a == "unknown" else name


def situation_tags(s: DamageState) -> list[int]:
    """질문 6개의 답 → 상황 번호(0~7). 여러 개가 겹칠 수 있다.
    0 공통은 항상. 모두 '아니요'면 1. 2(링크만 클릭)는 Q1 예이고 Q2~Q4 모두 아니요일 때만."""
    tags = {0}
    if _yes(s.clicked_url) and not (_yes(s.installed_app) or _yes(s.entered_personal_info) or _yes(s.entered_financial_info)):
        tags.add(2)
    for q, tag in ((s.installed_app, 3), (s.entered_personal_info, 4), (s.entered_financial_info, 5),
                   (s.lost_money, 6), (s.micropayment_damage, 7)):
        if _yes(q):
            tags.add(tag)
    if tags == {0} and not _yes(s.clicked_url):
        tags.add(1)
    return sorted(tags)


def select_step_ids(s: DamageState) -> list[str]:
    """피해 상태 → 절차 id 목록 (규칙 기반 기준선. Response Agent 평가 때 비교 대상)"""
    tags = set(situation_tags(s))
    ids: list[str] = []
    for tag in PRIORITY:
        if tag in tags:
            ids += SITUATION_STEPS[tag]
    # 링크를 눌렀는데 앱 설치는 안 했다고 답했어도, 정보 입력 등으로 2가 빠졌다면 몰래 설치된 앱만은 검사한다
    if _yes(s.clicked_url) and not _yes(s.installed_app):
        ids.append("scan_app")
    return list(dict.fromkeys(ids))


LABELS = [
    ("clicked_url", "링크 클릭"), ("installed_app", "앱 설치"), ("entered_personal_info", "개인정보 입력"),
    ("entered_financial_info", "금융정보 입력"), ("lost_money", "송금"), ("micropayment_damage", "소액·카드결제"),
]


def respond(s: DamageState) -> RespondResponse:
    situation = [_label(getattr(s, k), name) for k, name in LABELS if _yes(getattr(s, k))] or ["피해 없음"]

    uniq = [STEPS[i] for i in select_step_ids(s)]
    steps = [x for x in uniq if x.when == "now"] + [x for x in uniq if x.when == "today"]

    calls: list[CallButton] = []
    need112 = _yes(s.lost_money) or _yes(s.entered_financial_info) or _yes(s.micropayment_damage)
    need118 = _yes(s.clicked_url) or _yes(s.installed_app) or _yes(s.entered_personal_info) or _yes(s.entered_financial_info)
    if _yes(s.lost_money):
        calls.append(CallButton(label="112 신고", number="112"))
    if need118:
        calls.append(CallButton(label="118 상담", number="118"))
    if need112 and not _yes(s.lost_money):
        calls.append(CallButton(label="112 신고", number="112"))
    return RespondResponse(situation=situation, steps=steps, calls=calls)


# ---- /explain 재호출 (user_status 포함) — 예원 RAG의 데모 대역 ----
def rag_stages(us: DamageState | None) -> list[int]:
    """팀 문서 4-4 규칙: 6개 답 → 검색 단계 s0~s7. null 이면 s0, 모두 아니요면 s0+s1, '예'인 질문마다 단계 추가.
    (/respond 의 절차 선택 규칙과는 별개다. 실제 구현은 RAG 쪽 /explain 안에 있다)"""
    if us is None:
        return [0]
    stages = {0}
    for q, st in ((us.clicked_url, 2), (us.installed_app, 3), (us.entered_personal_info, 4),
                  (us.entered_financial_info, 5), (us.lost_money, 6), (us.micropayment_damage, 7)):
        if _yes(q):
            stages.add(st)
    if stages == {0}:
        stages.add(1)
    return sorted(stages)


STAGE_SRC = {
    "kisa": Source(id="kisa-2023-09#1", org="KISA", title="스미싱 피해 대응 안내 (데모)", url="https://www.boho.or.kr",
                   excerpt=DEMO_EXCERPT, score=0.79),
    "police": Source(id="police-ecrm#3", org="경찰청", title="사이버범죄 피해 대응 안내 (데모)", url="https://ecrm.police.go.kr",
                     excerpt=DEMO_EXCERPT, score=0.77),
    "fsc": Source(id="fsc-2026-10#2", org="금융위원회", title="피싱 피해 대응 안내 (데모)", url="https://www.fsc.go.kr",
                  excerpt=DEMO_EXCERPT, score=0.74),
    "uplus": Source(id="uplus-smishing#2", org="LG유플러스", title="스미싱 피해 대응 (데모)", excerpt=DEMO_EXCERPT, score=0.7),
}
# 단계별 데모 이유 (단계, 제목, 설명, 근거). 순서 = 급한 것부터 (6 → 5 → 3 → 7 → 4 → 2 → 1)
STAGE_REASONS = [
    (6, "빨리 신고할수록 돌려받을 가능성이 커요", "보낸 돈은 지급정지를 서둘러야 피해를 줄일 수 있어요.", "fsc"),
    (5, "입력한 금융정보로 돈이 빠져나갈 수 있어요", "계좌·카드번호와 인증번호는 바로 결제나 이체에 쓰일 수 있어요.", "fsc"),
    (3, "설치한 앱이 문자와 금융정보를 빼낼 수 있어요", "악성 앱은 인증 문자 같은 정보를 몰래 보내 추가 피해로 이어질 수 있어요.", "police"),
    (7, "모르는 결제는 신고해 취소를 요청할 수 있어요", "휴대폰 소액결제나 카드 결제가 생겼다면 결제한 곳에 부정결제를 신고해요.", "uplus"),
    (4, "입력한 개인정보로 명의도용이 생길 수 있어요", "내 이름으로 계좌나 휴대폰이 새로 만들어질 수 있어 차단 서비스가 필요해요.", "fsc"),
    (2, "링크만 눌러도 악성 앱이 깔릴 수 있어요", "문자 속 링크는 악성 앱 설치 파일로 이어지는 경우가 많아 몰래 설치된 앱이 없는지 확인해야 해요.", "police"),
    (1, "아직 피해가 생긴 건 아니에요", "링크를 누르지 않았다면 문자를 지우고 번호를 차단하면 돼요.", "kisa"),
]


def explain(text: str, verdict: str, user_status: DamageState | None = None) -> ExplainResponse:
    if user_status is None:
        return explain_message(text, verdict)
    stages = set(rag_stages(user_status))
    reasons = [Reason(title=t, detail=d, source_ids=[STAGE_SRC[k].id]) for st, t, d, k in STAGE_REASONS if st in stages][:4]
    used = {i for r in reasons for i in (r.source_ids or [])}
    return ExplainResponse(reasons=reasons, sources=[s for s in STAGE_SRC.values() if s.id in used])


SAMPLE_SMISHING = "[Web발신]\n[한빛택배] 고객님의 택배가 주소지 불일치로 보관 중입니다. 아래 링크에서 주소를 수정해 주세요.\nhttp://hanbit-dlvr.xyz/k2Rx"
