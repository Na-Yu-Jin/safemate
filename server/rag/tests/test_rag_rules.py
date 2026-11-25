"""RAG 규칙 단위 테스트 — DB·Gemini·인터넷 없이 실행됩니다.
실행: server 폴더에서  python -m pytest -q
"""
import itertools
from types import SimpleNamespace

from rag.postprocess import build_response, merge_sms_info, strip_action, to_similarity
from rag.stages import map_status_to_stages

FIELDS = ["clicked_url", "installed_app", "entered_personal_info",
          "entered_financial_info", "lost_money", "micropayment_damage"]


def _ref(status):
    picked = [i + 2 for i, f in enumerate(FIELDS) if status[f] in ("yes", "unknown")]
    return [0] + picked if picked else [0, 1]


def test_stage_mapping_all_729():
    assert map_status_to_stages(None) == [0]
    for v in itertools.product(["yes", "no", "unknown"], repeat=6):
        s = dict(zip(FIELDS, v))
        assert map_status_to_stages(s) == _ref(s)


def test_stage_mapping_pydantic_like():
    class M:  # pydantic 모델처럼 model_dump()만 있는 객체
        def model_dump(self):
            return {"clicked_url": "yes", "installed_app": "unknown"}
    assert map_status_to_stages(M()) == [0, 2, 3]


def test_link_phone_by_regex():
    info = merge_sms_info("유형: 택배 | 요구·유도 행동: 링크 클릭 | 링크 포함: 아니오",
                          "택배 반송 주소 확인 http://abc-dlvr.xyz/k2")
    assert "링크 포함: 예" in info and info.count("링크 포함") == 1
    assert "전화번호 포함: 예" in merge_sms_info("", "본인 아닐시 문의 1688-0000")
    assert "링크 포함: 아니오 | 전화번호 포함: 아니오" in merge_sms_info("", "오늘 저녁에 비 온대요")


def test_strip_action_keeps_risk_sentence():
    out = strip_action("지인을 사칭한 스미싱일 수 있습니다. 링크를 누르기 전 직접 연락해 확인해야 합니다.")
    assert out == "지인을 사칭한 스미싱일 수 있습니다."


def _doc(doc_id, no, text="원문"):
    return SimpleNamespace(page_content=text, metadata={
        "doc_id": doc_id, "chunk_no": no, "기관": "KISA", "제목": "제목",
        "출처URL": "https://example.org", "게시일": "2024-01-04"})


def test_build_response_contract():
    results = [(_doc("kisa-2024-01", 1), 0.6), (_doc("skt-smishing", 1), 0.8)]
    raw = [
        {"title": "링크 클릭 유도", "detail": "악성 앱이 설치될 수 있습니다.", "source_ids": [1, 9]},
        {"title": "근거 없는 이유", "detail": "설명", "source_ids": [7]},
        {"title": "확인하세요", "detail": "안내", "source_ids": [2]},
    ]
    res = build_response(raw, results)
    assert [r["source_ids"] for r in res["reasons"]] == [["kisa-2024-01#1"]]
    ids = {s["id"] for s in res["sources"]}
    assert all(i in ids for r in res["reasons"] for i in r["source_ids"])
    assert ids == {"kisa-2024-01#1"}                     # 인용 안 한 자료는 sources에서 제외
    assert res["sources"][0]["score"] == to_similarity(0.6) == 0.7
    assert build_response([], results) == {"reasons": [], "sources": []}


def test_gemini_gets_masked_text(monkeypatch):
    """Gemini(외부)로 가는 글에는 전화번호·링크 경로·이름이 없어야 하고, 링크/전화 포함 표시는 원문 기준"""
    from rag import explainer

    sent = []
    doc = SimpleNamespace(page_content="자료", metadata={"doc_id": "d1", "chunk_no": 0,
                                                      "기관": "경찰청", "제목": "t", "게시일": "2026"})
    monkeypatch.setattr(explainer, "_load", lambda: {})
    monkeypatch.setattr(explainer, "_retrieve", lambda *a, **k: [(doc, 0.2)])
    monkeypatch.setattr(explainer, "_ask_llm", lambda system, user, *a, **k: sent.append(user) or '{"reasons": []}')

    text = "[국제발신] 김민지님 택배 주소 오류. 010-1234-5678 로 연락 또는 http://bad-site.xyz/a8Kd92 접속"
    explainer.explain(text, "smishing")

    assert len(sent) == 2
    for user in sent:
        assert "010-1234-5678" not in user and "a8Kd92" not in user and "김민지" not in user
        assert "bad-site.xyz" in user          # 도메인은 판별에 필요해서 남김
    assert "링크 포함: 예" in sent[1] and "전화번호 포함: 예" in sent[1]


# ---- 2차 개선 (3차 평가 전) ----

def test_link_reason_dropped_when_no_link():
    """문자에 링크가 없으면 링크를 이유로 쓴 것(지어냄)은 제외 (2차 평가 T16)"""
    from rag.postprocess import has_link
    results = [(_doc("kisa-2024-01", 1), 0.6)]
    raw = [
        {"title": "링크 클릭 유도", "detail": "악성 앱이 설치될 수 있습니다.", "source_ids": [1]},
        {"title": "금융기관 사칭", "detail": "대출을 미끼로 개인정보를 요구할 수 있습니다.", "source_ids": [1]},
    ]
    kept = build_response(raw, results, allow_link=False)
    assert [r["title"] for r in kept["reasons"]] == ["금융기관 사칭"]
    assert len(build_response(raw, results)["reasons"]) == 2      # 기본값은 그대로
    assert has_link("http://bad.xyz/a") and has_link("[URL] 확인") and not has_link("저금리 대출 가능 1588-0000")


def test_risk_signal():
    from rag.postprocess import has_risk_signal
    assert has_risk_signal("유형: 택배 | 요구·유도 행동: 없음 | 링크 포함: 예 | 전화번호 포함: 아니오")
    assert has_risk_signal("유형: 지인·가족 사칭 | 요구·유도 행동: 답장, 송금·상품권 | 링크 포함: 아니오 | 전화번호 포함: 아니오")
    assert not has_risk_signal("유형: 기타 | 요구·유도 행동: 없음 | 링크 포함: 아니오 | 전화번호 포함: 아니오")
    assert not has_risk_signal("유형: 알 수 없음 | 요구·유도 행동: 알 수 없음 | 링크 포함: 아니오 | 전화번호 포함: 아니오")


def _patch_explain(monkeypatch, replies):
    from rag import explainer
    sent = []
    doc = SimpleNamespace(page_content="자료", metadata={"doc_id": "d1", "chunk_no": 0,
                                                      "기관": "경찰청", "제목": "t", "게시일": "2026"})
    it = iter(replies)
    monkeypatch.setattr(explainer, "_load", lambda: {})
    monkeypatch.setattr(explainer, "_retrieve", lambda *a, **k: [(doc, 0.2)])
    monkeypatch.setattr(explainer, "_ask_llm", lambda system, user, *a, **k: sent.append(user) or next(it))
    return explainer, sent


REASON = '{"reasons": [{"title": "택배 사칭 가능성", "detail": "택배를 사칭할 수 있습니다.", "source_ids": [1]}]}'


def test_suspicious_empty_retried_once(monkeypatch):
    """suspicious + 링크 있음 + 빈 배열이면 한 번 더 생성 (2차 평가 S01·S02)"""
    explainer, sent = _patch_explain(monkeypatch, ["유형: 택배 | 요구·유도 행동: 링크 클릭",
                                                   '{"reasons": []}', REASON])
    res = explainer.explain("택배 주소 확인 http://dlv-chk.xyz", "suspicious")
    assert len(sent) == 3 and "[다시 확인]" in sent[2]
    assert [r["title"] for r in res["reasons"]] == ["택배 사칭 가능성"]


def test_no_retry_when_no_signal_or_smishing(monkeypatch):
    explainer, sent = _patch_explain(monkeypatch, ["유형: 기타 | 요구·유도 행동: 없음", '{"reasons": []}'])
    assert explainer.explain("오늘 회의 3시로 변경됐습니다", "suspicious") == {"reasons": [], "sources": []}
    assert len(sent) == 2                                    # 요구가 없는 문자는 빈 배열이 정답
    explainer, sent = _patch_explain(monkeypatch, ["유형: 택배 | 요구·유도 행동: 링크 클릭", '{"reasons": []}'])
    explainer.explain("택배 주소 확인 http://dlv-chk.xyz", "smishing")
    assert len(sent) == 2                                    # 재생성은 suspicious만


def test_type_analysis_skipped_when_short_on_time(monkeypatch):
    explainer, sent = _patch_explain(monkeypatch, [REASON])
    monkeypatch.setattr(explainer, "DEADLINE", 10.0)        # 10 - 유형 6초 < 생성 최소 8초
    res = explainer.explain("택배 주소 확인 http://dlv-chk.xyz", "smishing")
    assert len(sent) == 1 and res["reasons"]


def test_ask_llm_stops_at_deadline(monkeypatch):
    """Gemini가 늦게 응답해도 남은 시간에서 끊음 (2차 평가 최대 47.5초)"""
    import time as _t
    from rag import explainer

    def slow(**kw):
        _t.sleep(3)
        return SimpleNamespace(text="늦은 응답")
    fake = {"client": SimpleNamespace(models=SimpleNamespace(generate_content=slow)),
            "types": SimpleNamespace(GenerateContentConfig=lambda **kw: kw)}
    monkeypatch.setattr(explainer, "_load", lambda: fake)
    t0 = _t.time()
    try:
        explainer._ask_llm("s", "u", _t.time() + 1.0)
        assert False, "TimeoutError가 나야 함"
    except TimeoutError:
        pass
    assert _t.time() - t0 < 1.5
