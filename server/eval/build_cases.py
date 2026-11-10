"""평가용 정답표(respond_cases.json)를 만든다. 정답 규칙은 공식 자료(data/procedures.json references)를 기준으로 사람이 정한 것이다.
이 파일은 /respond 구현(mock_logic)을 import 하지 않는다. 구현과 정답이 서로 독립이어야 평가가 의미 있다.

질문 6개(Q1~Q6)의 예/아니요 64가지 + 질문 하나만 '모르겠어요'인 6가지 = 70케이스.

tags           : 절차를 고를 때 기준이 되는 상황 번호 0~7 (참고용. API 응답에는 없음)
required       : 빠지면 안 되는 절차
allowed        : 넣어도 되는 절차 (도움이 되지만 필수는 아님)
required_calls : 있어야 하는 전화 버튼
그 밖의 절차는 '오절차'로 센다. 예) 돈을 안 보냈는데 지급정지 요청 안내
"""
import itertools
import json
from pathlib import Path

KEYS = ["clicked_url", "installed_app", "entered_personal_info", "entered_financial_info", "lost_money", "micropayment_damage"]

RULES = {
    # 상황 번호: (필수, 허용, 근거)
    6: (["stop_payment"], [], "금융위원회 2024.9 — 송금 시 112 신고·지급정지"),
    5: (["lock_accounts", "card_stop", "report_ecrm"], ["pd_fss", "loan_block"],
        "금융위원회 2024.9 — 금융정보 유출 시 본인계좌 일괄 지급정지, 112·ECRM 신고 / 언론 보도 2025.9 — 카드 재발급"),
    3: (["remove_app", "lock_accounts", "call_118"], ["airplane", "scan_app", "micropay", "pd_fss", "loan_block"],
        "금융위원회 2024.9 — 악성앱 정보유출 시 본인계좌 일괄 지급정지, 118 상담 / 경찰청 — 악성앱 삭제·소액결제 차단"),
    7: (["report_payment"], ["report_ecrm", "micropay"], "언론 보도 2025.9 — 카드사·통신사 신고, 소액결제 차단"),
    4: (["pd_fss"], ["change_pw", "loan_block", "msafer"], "금융감독원 — 개인정보노출자 사고예방시스템 등록"),
    2: (["scan_app"], ["close_page", "micropay"], "경찰청 — 링크 클릭 시 악성앱 설치 여부 확인"),
    1: ([], ["block_number"], "피해 없음 — 차단만"),
    0: ([], ["delete_report"], "공통 — 문자 삭제·신고"),
}


def expected(state: dict) -> dict:
    y = {k: state[k] in ("yes", "unknown") for k in KEYS}
    tags = {0}
    if y["clicked_url"] and not (y["installed_app"] or y["entered_personal_info"] or y["entered_financial_info"]):
        tags.add(2)
    for k, t in [("installed_app", 3), ("entered_personal_info", 4), ("entered_financial_info", 5),
                 ("lost_money", 6), ("micropayment_damage", 7)]:
        if y[k]:
            tags.add(t)
    if not any(y.values()):
        tags.add(1)

    req, allow, why = [], [], []
    for t in sorted(tags):
        r, a, w = RULES[t]
        req += r; allow += a; why.append(f"{t}: {w}")
    if y["clicked_url"]:
        allow.append("scan_app")  # 링크를 눌렀으면 앱 검사는 언제나 도움이 된다
    calls = []
    if y["lost_money"] or y["entered_financial_info"] or y["micropayment_damage"]:
        calls.append("112")
    if y["clicked_url"] or y["installed_app"] or y["entered_personal_info"] or y["entered_financial_info"]:
        calls.append("118")
    req = list(dict.fromkeys(req))
    allow = [a for a in dict.fromkeys(allow) if a not in req]
    # 송금했다면 지급정지가 맨 처음이어야 한다
    first = "stop_payment" if y["lost_money"] else None
    return {"tags": sorted(tags), "required": req, "allowed": allow, "required_calls": calls,
            "first_step": first, "basis": why}


cases = []
for combo in itertools.product(["no", "yes"], repeat=len(KEYS)):
    state = dict(zip(KEYS, combo))
    cases.append({"id": "c" + "".join("1" if v == "yes" else "0" for v in combo), "state": state, **expected(state)})
# '모르겠어요'는 '예'와 같은 안내를 받아야 한다
for k in KEYS:
    state = {kk: "no" for kk in KEYS}; state[k] = "unknown"
    cases.append({"id": f"u_{k}", "state": state, **expected(state)})

out = Path(__file__).with_name("respond_cases.json")
out.write_text(json.dumps(cases, ensure_ascii=False, indent=1), encoding="utf-8")
print(f"{len(cases)}개 케이스 → {out.name}")
