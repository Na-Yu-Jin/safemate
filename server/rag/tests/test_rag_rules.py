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
