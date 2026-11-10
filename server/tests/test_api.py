"""실행: server 폴더에서  python -m pytest -q"""
import itertools
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

HERE = Path(__file__).parent


@pytest.fixture()
def client(tmp_path, monkeypatch):
    import db
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "test.db")
    monkeypatch.setenv("SAFEMATE_ADMIN_TOKEN", "test-token")
    import main
    with TestClient(main.app) as c:
        yield c


def test_health(client):
    assert client.get("/health").json()["ok"] is True


def test_detect_and_explain(client):
    d = client.post("/detect", json={"text": "[한빛택배] 주소 불일치 http://hanbit-dlvr.xyz/k2Rx"}).json()
    assert d["verdict"] == "smishing"
    e = client.post("/explain", json={"text": "[한빛택배] 주소 불일치 http://hanbit-dlvr.xyz/k2Rx", "verdict": "smishing"}).json()
    ids = {s["id"] for s in e["sources"]}
    for r in e["reasons"]:  # 이유가 가리키는 근거는 응답 안에 있어야 한다
        assert set(r["source_ids"]) <= ids


KEYS = ["clicked_url", "installed_app", "entered_personal_info", "entered_financial_info", "lost_money", "micropayment_damage"]


def test_respond_all_729_combinations(client):
    """질문 6개 x 예/아니요/모르겠어요 = 729가지 전부"""
    for combo in itertools.product(["yes", "no", "unknown"], repeat=6):
        state = dict(zip(KEYS, combo))
        r = client.post("/respond", json=state).json()
        whens = [s["when"] for s in r["steps"]]
        assert whens == sorted(whens, key=lambda w: w != "now"), state  # 지금 할 일이 먼저
        assert len({s["id"] for s in r["steps"]}) == len(r["steps"]), state  # 중복 없음
        assert set(r) == {"situation", "steps", "calls"}, state  # 팀 문서 5-5 응답 형식 그대로
        if state["lost_money"] != "no":
            assert r["steps"][0]["id"] == "stop_payment" and r["calls"][0]["number"] == "112", state
        # '모르겠어요'는 '예'와 같은 절차를 받는다
        as_yes = {k: ("yes" if v == "unknown" else v) for k, v in state.items()}
        r2 = client.post("/respond", json=as_yes).json()
        assert [s["id"] for s in r["steps"]] == [s["id"] for s in r2["steps"]], state


def test_explain_with_user_status(client):
    text = "[한빛택배] 주소 불일치 http://hanbit-dlvr.xyz/k2Rx"
    no = dict.fromkeys(KEYS, "no")
    first = client.post("/explain", json={"text": text, "verdict": "smishing", "user_status": None}).json()
    again = client.post("/explain", json={"text": text, "verdict": "smishing",
                                          "user_status": {**no, "installed_app": "yes"}}).json()
    assert first != again
    for r in (first, again):
        ids = {s["id"] for s in r["sources"]}
        for reason in r["reasons"]:
            assert set(reason["source_ids"]) <= ids  # 팀 문서 5-7 인계 5
    # user_status 를 빼면 null 과 같다
    assert client.post("/explain", json={"text": text, "verdict": "smishing"}).json() == first
    # 6개 중 하나라도 빠지면 422
    bad = {k: v for k, v in no.items() if k != "lost_money"}
    assert client.post("/explain", json={"text": text, "verdict": "smishing", "user_status": bad}).status_code == 422


def test_rag_stage_rule_matches_team_doc():
    """팀 문서 4-4 표"""
    import mock_logic
    from schemas import UserStatus
    no = dict.fromkeys(KEYS, "no")
    assert mock_logic.rag_stages(None) == [0]
    assert mock_logic.rag_stages(UserStatus(**no)) == [0, 1]
    assert mock_logic.rag_stages(UserStatus(**{**no, "clicked_url": "yes"})) == [0, 2]
    assert mock_logic.rag_stages(UserStatus(**{**no, "clicked_url": "unknown", "installed_app": "yes"})) == [0, 2, 3]
    assert mock_logic.rag_stages(UserStatus(**{**no, "micropayment_damage": "yes"})) == [0, 7]


def test_respond_rejects_old_4_question_format(client):
    old = {"clicked_url": "yes", "installed_app": "no", "entered_credentials": "no", "lost_money": "no"}
    assert client.post("/respond", json=old).status_code == 422


def test_procedure_db_is_consistent():
    import mock_logic
    for tag, ids in mock_logic.SITUATION_STEPS.items():
        assert 0 <= tag <= 7
        for i in ids:
            assert i in mock_logic.STEPS, (tag, i)
    assert sorted(mock_logic.PRIORITY) == list(range(8))


def test_mask_cases_match():
    from privacy import mask_text
    for c in json.loads((HERE / "mask_cases.json").read_text(encoding="utf-8")):
        assert mask_text(c["input"])[0] == c["expected"], c["input"]


def test_collect_stores_only_masked_text(client):
    raw = "홍길동님 택배 주소 확인 010-1234-5678 http://hanbit-dlvr.xyz/k2Rx?token=abc"
    body = {"text": raw, "sender_type": "mobile", "input_method": "paste", "verdict": "smishing",
            "score": 0.9, "model": "mock-rule", "app_version": "1.0.0"}
    sid = client.post("/collect", json=body).json()["id"]
    assert client.post(f"/collect/{sid}/feedback", json={"label": "correct", "user_label": "smishing"}).json()["ok"]

    csv = client.get("/admin/export.csv", headers={"X-Admin-Token": "test-token"}).text
    assert "010-1234-5678" not in csv and "홍길동" not in csv and "token=abc" not in csv
    assert "[이름]님" in csv and "[전화번호]" in csv and "hanbit-dlvr.xyz/[경로]" in csv

    stats = client.get("/admin/stats?token=test-token").json()
    assert stats["total"] == 1 and stats["user_reported_accuracy"] == 1.0


def test_feedback_unknown_id(client):
    assert client.post("/collect/nope/feedback", json={"label": "wrong", "user_label": "normal"}).status_code == 404


def test_admin_needs_token(client):
    assert client.get("/admin/stats").status_code == 401
    assert client.get("/admin/stats?token=wrong").status_code == 401


def test_ocr_rejects_non_image(client):
    r = client.post("/ocr", files={"image": ("a.txt", b"hello", "text/plain")})
    assert r.status_code == 400


def test_ocr_mock(client):
    r = client.post("/ocr", files={"image": ("a.png", b"\x89PNG", "image/png")}).json()
    assert r["text"] and r["engine"] == "mock"


def test_ocr_cleanup_rules():
    import ocr_engine as o
    assert o.fix_urls("httpllhanbit-dlvr XyzlkZRX") == "http://hanbit-dlvr.xyz/kZRX"
    assert o.fix_urls("택배가 주소지 불일치") == "택배가 주소지 불일치"
    for noise in ["2:41 5G 87%", "오늘 오후 2.40", "문자 메시지", "10월 3일 (금) 오후 2:40"]:
        assert o.is_noise(noise), noise
    assert not o.is_noise("[Web발신]")


def test_ocr_batch_csv(tmp_path):
    import csv
    import sys
    sys.path.insert(0, str(HERE.parent / "eval"))
    import ocr_batch
    from PIL import Image
    imgs = tmp_path / "imgs"
    imgs.mkdir()
    Image.new("RGB", (40, 40), "white").save(imgs / "a.png")
    (imgs / "note.txt").write_text("x")
    ans = tmp_path / "answers.csv"
    ans.write_text("file,text\na.png,\"[Web발신]\n[한빛택배] 고객님의 택배가 주소지 불일치로 보관 중입니다. 아래 링크에서 주소를 수정해 주세요.\nhttp://hanbit-dlvr.xyz/k2Rx\"\n", encoding="utf-8")
    out = tmp_path / "out.csv"
    assert ocr_batch.main([str(imgs), "--answers", str(ans), "--out", str(out)]) == 0
    rows = list(csv.DictReader(out.open(encoding="utf-8-sig")))
    by = {r["file"]: r for r in rows}
    assert by["note.txt"]["status"] == "unsupported"
    assert by["a.png"]["status"] == "success" and float(by["a.png"]["cer"]) == 0.0 and by["a.png"]["url_ok"] == "yes"
    assert ocr_batch.cer("abcd", "abce") == 0.25
