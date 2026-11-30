"""대응 안내 평가용 정답표(respond_cases.json)를 만든다.

왜 따로 만드나
  /respond 는 수빈님 절차 DB(respond/data/response_procedures.json)의 selection 규칙으로 절차를 고른다.
  이 정답표는 그 selection 규칙을 import 하지 않고, 공식 자료가 '이런 상황이면 이걸 하라'고 한 내용을
  질문별로 사람이 옮겨 적은 것이다. 그래서 DB 규칙을 바꾸거나, 나중에 LLM Response Agent 로 바꿔도
  같은 잣대로 잴 수 있다. (11/12 결정: 정답표 작성자와 절차 DB 작성자를 분리 → 작성 유진, DB 수빈)

판단 기준 (질문 하나하나에 대해)
  required   이 상황이면 공식 자료상 반드시 안내해야 하는 절차   → 빠지면 '누락'
  allowed    상황에 도움이 되는 절차 (안내해도 되고 안 해도 됨)
  forbidden  이 상황에서는 틀리거나 중복인 절차                  → 나오면 '오절차'
  그 밖에 어느 질문의 required·allowed 에도 없는 절차가 나오면 역시 '오절차'로 센다.
  '모르겠어요'는 '예'와 같은 안내를 받아야 한다 (놓치는 쪽이 더 위험 — 팀 결정).

케이스 (절차 DB v0.3 기준): 예/아니요 64가지 + 질문 하나만 '모르겠어요' 6가지 + 전부 '모르겠어요' 1가지 = 71개.
절차 id 는 DB 의 procedures 이름만 빌려 쓴다 (id 가 바뀌면 여기 RULES 도 고친다).

    python respond/eval/build_cases.py      (server 폴더에서) → respond/eval/respond_cases.json
"""
import itertools
import json
from pathlib import Path

KEYS = ["clicked_url", "installed_app", "entered_personal_info", "entered_financial_info", "lost_money", "micropayment_damage"]

# 근거 문서 (DB sources 의 id 와 같은 문서)
#   kisa_wedding           KISA 「청첩장 등 지인 사칭 스미싱 주의 권고」 2025.3
#   kisa_guide / kisa_holiday / kisa_isolation / kisa_password   KISA 보호나라 보안공지
#   fsc_warning            금융위원회 「최근 금융권 개인정보 유출사고에 따른 보이스피싱·스미싱 등 피해에 주의하세요」 2026.10
#   fsc_financial_exposure 금융위원회 「정부, 추석명절 보이스피싱 등 사이버사기 대응 요령 안내」
#   fsc_call_interception  금융위원회 「추석 명절 전후 보이스피싱 피해에 주의하세요!」
#   police_ecrm            경찰청 사이버범죄 신고시스템(ECRM) 안내
#   bc_card_phishing       금융감독원 소비자경보 (카드정보 피싱·부정결제 대응, BC카드 공식 사이트 게시)
RULES = {
    # 질문: (required, allowed, forbidden, 근거)
    "common": (
        ["stop_interaction"], ["kisa_smishing_help"], [],
        "kisa_wedding·fsc_call_interception — 의심 링크 재접속·문자 속 번호로 전화 금지, 공식 대표번호로 확인. 보호나라·118 확인은 언제나 도움",
    ),
    "clicked_url": (
        ["kisa_smishing_help"], ["check_downloaded_apk", "isolate_device", "remove_malicious_app", "check_mobile_billing"], [],
        "kisa_guide·kisa_wedding — 링크를 눌렀으면 118 상담·스미싱 확인, 내려받은 APK 삭제, 백신 점검, 소액결제 확인",
    ),
    "installed_app": (
        ["isolate_device", "remove_malicious_app", "protect_exposed_finances", "kisa_smishing_help"],
        ["check_mobile_billing", "register_identity_exposure", "change_exposed_password"], ["check_downloaded_apk"],
        "kisa_isolation·kisa_holiday — 비행기 모드로 통신 차단 후 악성 앱 삭제 / fsc_financial_exposure — 악성 앱으로 금융정보 유출 우려 시 금융회사 연락·일괄 지급정지. "
        "이미 설치했으면 'APK 파일만 받았을 때' 절차는 맞지 않음",
    ),
    "entered_personal_info": (
        ["register_identity_exposure", "change_exposed_password"], ["check_mobile_billing"], [],
        "fsc_warning — 주민등록번호 등 노출 시 개인정보노출자 사고예방시스템 등록 / kisa_password — 입력한 비밀번호 변경 / kisa_wedding — 소액결제 확인",
    ),
    "entered_financial_info": (
        ["protect_exposed_finances"], ["register_identity_exposure", "report_financial_loss"], [],
        "fsc_financial_exposure — 계좌·카드·인증정보 노출 시 금융회사 콜센터에 알리고 본인계좌 일괄 지급정지 문의. 피해가 의심되면 112 지급정지도 가능",
    ),
    "lost_money": (
        ["report_financial_loss", "get_police_confirmation", "submit_bank_relief"], ["protect_exposed_finances"], [],
        "fsc_warning·fsc_financial_exposure — 송금 피해는 112 또는 금융회사에 즉시 지급정지 요청 / police_ecrm — 사건사고사실확인원 발급 후 금융회사에 피해구제 신청",
    ),
    # Q6 은 '모르는 휴대폰 소액결제나 카드 결제' 하나로 묻고 결제 종류를 따로 받지 않는다 (API 명세 4-3, 절차 DB v0.3)
    # → 휴대폰 소액결제 대응과 카드 부정결제 대응을 둘 다 안내해야 한다.
    "micropayment_damage": (
        ["prepare_mobile_billing_evidence", "get_police_confirmation", "dispute_mobile_billing",
         "report_card_fraud", "submit_card_relief"], [], ["check_mobile_billing"],
        "kisa_wedding·police_ecrm — 통신사에 소액결제 피해 신고·확인서, 경찰 확인원으로 과금 정정 요청 / "
        "bc_card_phishing(금융감독원 소비자경보) — 카드사에 즉시 알려 정지·재발급, 112 신고, 카드사에 보상 신청. "
        "피해가 이미 확인됐으므로 '내역을 확인해 보세요' 절차는 중복",
    ),
}


def expected(state: dict) -> dict:
    hit = {k: state[k] in ("yes", "unknown") for k in KEYS}
    parts = ["common"] + [k for k in KEYS if hit[k]]
    req, allow, forbid, why = [], [], [], []
    for p in parts:
        r, a, f, w = RULES[p]
        req += r; allow += a; forbid += f; why.append(f"{p}: {w}")
    forbid = list(dict.fromkeys(forbid))
    req = [x for x in dict.fromkeys(req)]
    allow = [x for x in dict.fromkeys(allow) if x not in req and x not in forbid]

    calls = []
    if hit["lost_money"] or hit["micropayment_damage"]:
        calls.append("112")  # 돈이 빠져나갔거나 카드 부정결제면 112 가 먼저
    if hit["clicked_url"] or hit["installed_app"]:
        calls.append("118")  # 링크·앱은 KISA 118 상담
    return {
        "required": req, "allowed": allow, "forbidden": forbid, "required_calls": calls,
        # 지급정지는 시간이 생명 → 맨 앞. 단 앱을 설치했으면 '통신 차단'은 그보다 앞에 와도 된다:
        # 전화 가로채기 앱이 112·금융회사로 거는 전화를 사기범에게 돌릴 수 있어서 (fsc_call_interception, kisa_isolation)
        "first_step": "report_financial_loss" if hit["lost_money"] else None,
        "may_precede_first": ["isolate_device"] if hit["lost_money"] and hit["installed_app"] else [],
        "first_call": "112" if hit["lost_money"] or hit["micropayment_damage"] else None,
        "unknown_marks": sum(state[k] == "unknown" for k in KEYS),  # 상황 칩에 '?' 가 붙어야 하는 개수
        "no_damage": not any(hit.values()),  # 전부 '아니요'면 상황은 '피해 없음' 하나
        "basis": why,
    }


def build() -> list[dict]:
    cases = []
    for combo in itertools.product(["no", "yes"], repeat=len(KEYS)):
        state = dict(zip(KEYS, combo))
        cases.append({"id": "c" + "".join("1" if v == "yes" else "0" for v in combo), "state": state, **expected(state)})
    for k in KEYS:
        state = {kk: "no" for kk in KEYS}
        state[k] = "unknown"
        cases.append({"id": f"u_{k}", "state": state, **expected(state)})
    state = {k: "unknown" for k in KEYS}
    cases.append({"id": "u_all", "state": state, **expected(state)})
    return cases


if __name__ == "__main__":
    cases = build()
    out = Path(__file__).with_name("respond_cases.json")
    out.write_text(json.dumps(cases, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(cases)}개 케이스 → {out.name}")
