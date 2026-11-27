"""Gemini 응답 → API 응답 형식 변환과 검증. 외부 패키지 없이 동작합니다."""
import json
import re

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

# 링크·전화번호 포함 여부는 LLM 대신 정규식으로 확정 (OCR로 깨진 https, 서버 [URL] 치환도 링크로 인식)
URL_RE = re.compile(r"(\[URL\]|https?|www\.|\b[a-z0-9-]+\.(?:com|kr|net|xyz|top|me|to|co|ly|io|pro|sale|es)\b)", re.I)
PHONE_RE = re.compile(r"(\b0\d{1,2}[-\s]?\d{3,4}[-\s]?\d{4}\b|\b1[5-9]\d{2}[-\s]?\d{4}\b)")

# 이유 문장에서 '링크'를 언급하는지 (문자에 링크가 없는데 링크를 이유로 쓰면 지어낸 것)
LINK_MENTION_RE = re.compile(r"(링크|URL|단축\s?주소|인터넷\s?주소|웹\s?주소|사이트\s?주소|주소를\s?(누르|클릭))", re.I)

# 대응·행동 안내 말투 (/explain은 위험 이유만, 대응 절차는 /respond 담당)
ACTION_RE = re.compile(r"(하세요|하십시오|해\s?주세요|하시기\s?바랍니다|하는\s?것이\s?좋|하지\s?마세요|해야\s?합니다|것이\s?안전|말아야\s?합니다)")


def link_phone_flags(text):
    link = "예" if URL_RE.search(text) else "아니오"
    phone = "예" if PHONE_RE.search(text) else "아니오"
    return f"링크 포함: {link} | 전화번호 포함: {phone}"


def merge_sms_info(llm_line, text):
    """LLM 유형 분석 첫 줄 + 정규식 판단. LLM이 실패하면 정규식 결과만 사용"""
    first = (str(llm_line or "").strip().splitlines() or [""])[0]
    first = re.sub(r"\s*\|\s*(링크|전화번호)\s?포함:.*$", "", first).strip()
    if not first:
        first = "유형: 알 수 없음 | 요구·유도 행동: 알 수 없음"
    return f"{first} | {link_phone_flags(text)}"


def has_risk_signal(sms_info):
    """sms_info에 링크·전화번호가 있거나 요구·유도 행동이 있으면 True.
    프롬프트 규칙 10: 이런 문자는 suspicious여도 reasons를 빈 배열로 두면 안 됨"""
    info = str(sms_info or "")
    if "링크 포함: 예" in info or "전화번호 포함: 예" in info:
        return True
    m = re.search(r"요구·유도 행동:\s*([^|]*)", info)
    if not m:
        return False
    actions = [a.strip() for a in re.split(r"[,/·]", m.group(1)) if a.strip()]
    return any(a not in {"없음", "알 수 없음"} for a in actions)


def strip_action(text):
    """대응 안내 문장만 제거하고 나머지 위험 설명은 살림"""
    sents = re.split(r"(?<=[.다요])\s+", str(text).strip())
    return " ".join(s for s in sents if not ACTION_RE.search(s)).strip()


def chunk_id(meta):
    return f"{meta['doc_id']}#{meta['chunk_no']}"


def to_similarity(dist):
    """Chroma L2 거리(정규화 벡터, 제곱 L2 = 2-2cos) → 0~1 유사도"""
    return round(max(0.0, min(1.0, 1 - float(dist) / 2)), 4)


def parse_reasons(raw):
    try:
        data = json.loads(raw)
        return data.get("reasons", []) if isinstance(data, dict) else []
    except Exception:
        return []


def has_link(text):
    return bool(URL_RE.search(str(text or "")))


def build_response(raw_reasons, results, allow_link=True):
    """LLM이 인용한 자료 번호 → sources[].id 로 변환.
    - 없는 번호는 버림, 유효한 근거가 하나도 없는 이유는 제외
    - 대응 안내 문장은 제거 (제목이 안내면 이유 전체 제외)
    - allow_link=False(문자에 링크가 없고 사용자도 링크를 눌렀다고 답하지 않음)면
      링크를 언급하는 이유는 지어낸 것이므로 제외
    - 모든 reasons[].source_ids 가 sources[].id 에 존재하도록 보장"""
    by_no = {i: (d, s) for i, (d, s) in enumerate(results, 1)}
    reasons = []
    for r in raw_reasons:
        if not isinstance(r, dict):
            continue
        ids = []
        for n in r.get("source_ids", []) or []:
            try:
                n = int(n)
            except (TypeError, ValueError):
                continue
            if n in by_no:
                cid = chunk_id(by_no[n][0].metadata)
                if cid not in ids:
                    ids.append(cid)
        title = str(r.get("title", "")).strip()
        detail = str(r.get("detail", "")).strip()
        if ACTION_RE.search(title):
            continue
        if not allow_link and LINK_MENTION_RE.search(f"{title} {detail}"):
            continue
        detail = strip_action(detail)
        if ids and title and detail:
            reasons.append({"title": title, "detail": detail, "source_ids": ids})

    kept = {i for r in reasons for i in r["source_ids"]}
    sources = []
    for d, dist in results:
        m = d.metadata
        cid = chunk_id(m)
        if cid not in kept or any(s["id"] == cid for s in sources):
            continue
        pub = m.get("게시일", "")
        sources.append({
            "id": cid,
            "org": m.get("기관", ""),
            "title": m.get("제목", ""),
            "url": m.get("출처URL") or None,
            "excerpt": d.page_content,                      # 원문 그대로
            "score": to_similarity(dist),
            "published": pub if DATE_RE.match(str(pub)) else None,
        })
    return {"reasons": reasons, "sources": sources}
