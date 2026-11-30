"""피해 상황 답(user_status) → 검색 단계(s0~s7) 변환. 외부 패키지 없이 동작합니다.

규칙 (API 문서 4-4)
- user_status가 None(질문 전)         → [0]
- 6개 모두 no                          → [0, 1]
- yes 또는 unknown인 질문의 단계를 s0에 합침 (Q1→s2, Q2→s3, ..., Q6→s7)
"""

# 필드명 → (단계, 사용자 상황 설명). 필드명은 API 문서 4-3과 같습니다.
STATUS_STAGE = {
    "clicked_url":            (2, "문자의 링크를 눌렀음"),
    "installed_app":          (3, "앱(APK)을 설치했음"),
    "entered_personal_info":  (4, "개인정보(이름, 주민번호, 주소, ID, 비밀번호)를 입력했음"),
    "entered_financial_info": (5, "금융정보(계좌, 카드, OTP, 인증번호)를 입력했음"),
    "lost_money":             (6, "계좌이체 등 실제 금전 피해가 발생했음 (소액결제 제외)"),
    "micropayment_damage":    (7, "소액결제 피해가 발생했음"),
}


def to_dict(user_status):
    """dict / pydantic 모델 / None 을 모두 dict 또는 None으로 맞춤"""
    if user_status is None:
        return None
    if isinstance(user_status, dict):
        return user_status
    for attr in ("model_dump", "dict"):          # pydantic v2 / v1
        if hasattr(user_status, attr):
            return getattr(user_status, attr)()
    return dict(user_status)


def norm_answer(v):
    """yes / no / unknown 으로 통일. 그 외 값·누락은 no"""
    v = getattr(v, "value", v)                   # Enum 대응
    if isinstance(v, bool):
        return "yes" if v else "no"
    v = str(v).strip().lower() if v is not None else ""
    if v in {"yes", "y", "예", "네", "true"}:
        return "yes"
    if v in {"unknown", "모르겠어요", "모름"}:
        return "unknown"
    return "no"


def map_status_to_stages(user_status):
    status = to_dict(user_status)
    if status is None:
        return [0]
    picked = {s for f, (s, _) in STATUS_STAGE.items() if norm_answer(status.get(f)) != "no"}
    return sorted({0} | picked) if picked else [0, 1]


def describe_situation(user_status):
    """프롬프트와 단계 검색 쿼리에 넣는 '사용자 상황' 문장"""
    status = to_dict(user_status)
    if status is None:
        return "사용자 상황 질문 전: 피해 여부를 알 수 없음"
    yes = [d for f, (_, d) in STATUS_STAGE.items() if norm_answer(status.get(f)) == "yes"]
    unk = [d for f, (_, d) in STATUS_STAGE.items() if norm_answer(status.get(f)) == "unknown"]
    parts = []
    if yes:
        parts.append("확실히 해당함: " + ", ".join(yes))
    if unk:
        parts.append("사용자가 모르겠다고 답함: " + ", ".join(unk))
    return "\n".join(parts) if parts else "문자를 받았지만 링크 클릭, 앱 설치, 정보 입력, 금전 피해 모두 없음"
