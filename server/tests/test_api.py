"""실행: server 폴더에서  python -m pytest -q"""
import itertools
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

HERE = Path(__file__).parent


@pytest.fixture()
def client(tmp_path, monkeypatch):
    from common import db
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "test.db")
    monkeypatch.setenv("SAFEMATE_ADMIN_TOKEN", "test-token")
    import main
    with TestClient(main.app) as c:
        yield c


def test_health(client):
    assert client.get("/health").json()["ok"] is True


def test_detect_and_explain(client):
    d = client.post("/detect", json={"text": "[한빛택배] 주소 불일치 http://hanbit-dlvr.xyz/k2Rx"}).json()
    assert d["verdict"] in ("smishing", "suspicious")  # 보류 구간이 있으면 짧은 예시는 '주의 필요'일 수 있다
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
        ids = [x["id"] for x in r["steps"]]
        assert "stop_interaction" in ids and "kisa_smishing_help" in ids, state  # 공통 절차
        if state["lost_money"] != "no":
            assert "report_financial_loss" in ids and r["calls"][0]["number"] == "112", state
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
    from common import mock_logic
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
    """수빈님 절차 DB: 선택 규칙이 가리키는 절차·출처·연락처가 모두 있어야 한다"""
    db = json.loads((HERE.parent / "respond" / "data" / "response_procedures.json").read_text(encoding="utf-8-sig"))
    procedures, fields = db["procedures"], db["input"]["required_fields"]
    sel = db["selection"]
    ids = set(sel["common"])
    for f in fields:
        for v in ("yes", "no"):
            ids |= set(sel["per_field"][f][v].get("add", [])) | set(sel["per_field"][f][v].get("suppress", []))
    for rule in sel["additional_rules"]:
        ids |= set(rule["add"])
    assert ids <= set(procedures)
    for p in procedures.values():
        assert p["priority"] in ("now", "today")
        assert all(s in db["sources"] for s in p["source_ids"])
        assert all(c in db["contacts"] for c in p["contact_ids"])
    # 앱 데모 모드가 쓰는 사본과 같은 파일이어야 한다
    assert (HERE.parent.parent / "mobile" / "src" / "lib" / "response_procedures.json").read_bytes() == \
        (HERE.parent / "respond" / "data" / "response_procedures.json").read_bytes()


def test_respond_matches_db_scenarios(client):
    """수빈님 보고서 3장 예시와 디자인 보드 08 화면"""
    no = dict.fromkeys(KEYS, "no")
    a = client.post("/respond", json={**no, "clicked_url": "yes", "installed_app": "yes"}).json()
    assert [x["id"] for x in a["steps"]] == ["isolate_device", "protect_exposed_finances", "stop_interaction",
                                             "remove_malicious_app", "check_mobile_billing", "kisa_smishing_help"]
    assert a["situation"] == ["링크 클릭", "앱 설치"] and [c["number"] for c in a["calls"]] == ["118"]
    b = client.post("/respond", json={**no, "lost_money": "yes", "micropayment_damage": "yes"}).json()
    ids = [x["id"] for x in b["steps"]]
    assert ids.count("get_police_confirmation") == 1 and "check_mobile_billing" not in ids  # 한 번만, suppress
    assert [c["number"] for c in b["calls"]] == ["112", "118"]
    c = client.post("/respond", json={**no, "installed_app": "unknown"}).json()
    assert c["situation"] == ["앱 설치?"]
    assert client.post("/respond", json=no).json()["situation"] == ["피해 없음"]
    assert all(" " not in (x["url"] or "") and "스미싱" not in (x["url"] or "") for x in a["steps"])  # 한글 주소는 인코딩


@pytest.mark.parametrize("bad", [
    {k: "no" for k in KEYS if k != "lost_money"},          # 빠진 필드
    {**dict.fromkeys(KEYS, "no"), "lost_money": None},     # null
    {**dict.fromkeys(KEYS, "no"), "lost_money": "maybe"},  # 허용 밖 값
])
def test_respond_invalid_is_422(client, bad):
    assert client.post("/respond", json=bad).status_code == 422


def test_mask_cases_match():
    from common.privacy import mask_text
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
    from ocr import cleanup as o
    assert o.fix_urls("httpllhanbit-dlvr XyzlkZRX") == "http://hanbit-dlvr.xyz/kZRX"
    assert o.fix_urls("택배가 주소지 불일치") == "택배가 주소지 불일치"
    for noise in ["2:41 5G 87%", "오늘 오후 2.40", "문자 메시지", "10월 3일 (금) 오후 2:40"]:
        assert o.is_noise(noise), noise
    assert not o.is_noise("[Web발신]")


def test_ocr_joins_wrapped_links():
    """문자 앱은 긴 링크를 줄 끝에서 끊는다 → 도메인이 끊기지 않게 이어 붙인다"""
    from ocr import cleanup as o
    assert o.join_url_lines(["주소 변경 부탁드립니다.[ wsd.cjt", "hemaaj.com/8trhvv ]"]) == ["주소 변경 부탁드립니다.[ wsd.cjthemaaj.com/8trhvv ]"]
    assert o.join_url_lines(["http://hanbit-", "dlvr.xyz/k2Rx"]) == ["http://hanbit-dlvr.xyz/k2Rx"]
    assert o.join_url_lines(["안내 www.naver.com", "abc 확인"]) == ["안내 www.naver.com", "abc 확인"]  # 끝난 링크 뒤 영단어는 그대로
    assert o.join_url_lines(["택배 주소를", "확인하세요"]) == ["택배 주소를", "확인하세요"]  # 한글 줄은 그대로
    assert o.join_url_lines(["내용보기: http://go24.u9zp", ".icu"]) == ["내용보기: http://go24.u9zp.icu"]
    assert o.join_url_lines(["www.naver.com", "...그리고"]) == ["www.naver.com", "...그리고"]


def test_fix_urls_keeps_correct_links():
    """제대로 읽힌 링크는 건드리지 않는다 (예전엔 'https://lifelong' 의 l, 'http://1004' 의 1 을 지웠다)"""
    from ocr import cleanup as o
    for url in ["https://lifelong.inhatc.ac.kr", "http://1004.kr", "https://linkstelegram.com"]:
        assert o.fix_urls(url) == url
    assert o.fix_urls("httpllhanbit-dlvr XyzlkZRX") == "http://hanbit-dlvr.xyz/kZRX"


def test_ocr_dark_mode_is_inverted():
    import io
    from ocr import engine as o
    from PIL import Image
    buf = io.BytesIO(); Image.new("RGB", (1000, 400), "black").save(buf, "PNG")
    arr = o._load_image(buf.getvalue(), o.DEFAULT_OPTS)
    assert arr.mean() > 200  # 검은 바탕 → 흰 바탕
    small = io.BytesIO(); Image.new("RGB", (500, 900), "white").save(small, "PNG")
    keep = {**o.DEFAULT_OPTS, "keep_resolution": True}
    assert o._load_image(small.getvalue(), keep).shape[1] == 1000  # 스위치를 켜면 좁은 캡처는 2배로


def test_ocr_default_opts_follow_real_capture_eval():
    """채린님 실제 캡처 20장(11/16): keep_resolution·retry_low 를 켜면 링크·CER 이 나빠져 기본값은 끈다"""
    from ocr import engine as o
    assert o.DEFAULT_OPTS == {"keep_resolution": False, "dark_invert": True, "retry_low": False, "join_url_lines": True}


def test_ocr_batch_csv(tmp_path):
    import csv
    import sys
    sys.path.insert(0, str(HERE.parent / "ocr" / "eval"))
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


def test_respond_answer_key():
    """eval/respond_cases.json(공식 자료 기준 정답표)으로 /respond 를 채점 — 하나라도 틀리면 실패"""
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "respond" / "eval"))
    import build_cases
    import eval_respond
    import json
    saved = json.loads((Path(eval_respond.HERE) / "respond_cases.json").read_text(encoding="utf-8"))
    assert saved == json.loads(json.dumps(build_cases.build(), ensure_ascii=False)), "build_cases.py 를 고쳤으면 다시 실행해 정답표를 갱신하세요"
    assert eval_respond.main([]) == 0


def test_respond_answer_key_catches_mistakes():
    """정답표가 실제로 틀린 안내를 잡아내는지 (절차 빠짐 / 112보다 다른 절차 먼저 / 중복 절차)"""
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "respond" / "eval"))
    import build_cases
    import eval_respond
    c = next(x for x in build_cases.build() if x["id"] == "c000011")  # 계좌이체 + 소액결제
    from common import mock_logic
    from schemas import UserStatus
    from main import respond_steps
    good = respond_steps(UserStatus(**c["state"])).model_dump()
    assert eval_respond.check(c, good)["problems"] == {}
    missing = {**good, "steps": [s for s in good["steps"] if s["id"] != "submit_bank_relief"]}
    assert "누락" in eval_respond.check(c, missing)["problems"]
    late = {**good, "steps": good["steps"][1:] + good["steps"][:1]}
    assert "첫절차" in eval_respond.check(c, late)["problems"]
    dup = {**good, "steps": good["steps"] + [{"id": "check_mobile_billing", "when": "today"}]}
    assert "오절차" in eval_respond.check(c, dup)["problems"]


def test_ocr_real_capture_issues():
    """채린님 실제 캡처 20장 검증(11/16)에서 나온 문제"""
    from ocr import cleanup as o
    # 점이 공백으로, '/' 가 l 로 읽힌 링크 (.run .it 등 영어 단어와 같은 도메인 끝)
    assert o.fix_urls("sw runlu") == "sw.run/u"
    assert o.fix_urls("linkr itl") == "linkr.it/"
    assert o.fix_urls("vo lalAbCd") == "vo.la/AbCd" and o.fix_urls("https://vo la") == "https://vo.la"
    assert o.fix_urls("go to school") == "go to school" and o.fix_urls("check it out") == "check it out"
    # 아이폰 상단 발신자 줄: 끝의 '>', 세 자리 대표번호, iMessage 이메일
    assert o.sender_from("+82 10-1234-5678 >") == "+82 10-1234-5678"
    for chevron in [">", "›", ")", "l", "I", "|"]:  # 번호 오른쪽 회색 '>' 를 OCR 이 읽는 여러 모양 (채린님 캡처)
        assert o.sender_from(f"+7 (705) 908-12-34 {chevron}") == "+7 (705) 908-12-34", chevron
    assert o.sender_from("114") == "114" and o.sender_from("100") is None
    assert o.sender_from("someone@icloud.com") == "someone@icloud.com"
    # 날짜 구분선·'문자 메시지 · SMS' 는 지우고, 본문 속 날짜는 남긴다
    for noise in ["2026년 11월 3일 (월) 오후 2:41", "2026년 11월 3일", "문자 메시지 • SMS", "2026.11.03", "87"]:
        assert o.is_noise(noise), noise
    assert not o.is_noise("2026년 11월 3일까지 납부하세요")
    # 화면 위쪽 '114' 줄은 지워지지 않고 발신번호로
    r = o.assemble([(500, 100, 40, "114", .9), (72, 700, 50, "고객님 요금 안내", .9)], 2556, "test")
    assert r.sender == "114" and r.text == "고객님 요금 안내"


def test_ocr_broken_link_examples_1117():
    """채린님이 공유한 깨진 링크(11/17, 수정 코드 적용 후 라이트 9건)"""
    from ocr import cleanup as o
    # https:// 앞부분 깨짐
    assert o.fix_urls("httpssllvo.la/OatdzBA") == "https://vo.la/OatdzBA"
    assert o.fix_urls("hitpsllswrunlusy").startswith("https://")
    assert o.fix_urls("httpsllfb-melEsKn").startswith("https://")
    # 서브도메인 뒤에서 갈라짐: 같은 줄(공백) / 다음 줄
    assert o.fix_urls("https://q wooricard.com/이용대금명세") == "https://q.wooricard.com/이용대금명세"
    assert o.fix_urls("https://fido kt.com/ktauthRun") == "https://fido.kt.com/ktauthRun"
    assert o.join_url_lines(["확인 https://q", "wooricard.com/이용"]) == ["확인 https://q.wooricard.com/이용"]
    assert o.join_url_lines(["https://fido", "kt.com/ktauthRun"]) == ["https://fido.kt.com/ktauthRun"]
    # 이미 맞는 것·일반 문장은 그대로
    for ok in ["https://lifelong.inhatc.ac.kr", "http://1004.kr", "https://vo.la/abc", "https 주소 확인", "hips and knees"]:
        assert o.fix_urls(ok) == ok, ok
    assert o.join_url_lines(["http://hanbit-", "dlvr.xyz/k2Rx"]) == ["http://hanbit-dlvr.xyz/k2Rx"]


def test_ocr_batch_loose_url():
    import sys
    sys.path.insert(0, str(HERE.parent / "ocr" / "eval"))
    import ocr_batch
    assert ocr_batch.url_ok("sw run/abc", "https://sw.run/abc") == "no"
    assert ocr_batch.url_loose("sw run/abc", "https://sw.run/abc") == "yes"
    assert ocr_batch.url_loose("다른 글자", "https://sw.run/abc") == "no"


def test_ocr_cropped_capture_keeps_number_line():
    """말풍선만 잘라 낸 캡처: 첫 줄이 번호뿐이어도 발신번호로 빼지 않고 본문에 남긴다"""
    from ocr import cleanup as o
    boxes = [(40, 30, 40, "1588-0000", .9), (40, 90, 40, "위 번호로 연락 주세요", .9)]
    cropped = o.assemble(boxes, height=300, width=1000, engine="test")
    assert cropped.sender is None and cropped.text.startswith("1588-0000")
    full = o.assemble([(500, 300, 40, "1588-0000 >", .9), (72, 900, 50, "위 번호로 연락 주세요", .9)],
                      height=2556, width=1179, engine="test")
    assert full.sender == "1588-0000" and full.text == "위 번호로 연락 주세요"


def test_ocr_misread_screen_text_1130():
    """실제 캡처 100장 평가(11/30): 틀리게 읽힌 화면 글자가 문자 내용에 섞여 판정 점수를 올렸다 (같은 문자 0.02 → 0.98)"""
    from ocr import cleanup as o
    for noise in ["문자 어시지 . SMS", "모자 메시지 . SMS", "문자 메시지 RCS", "문자 메시지 SMVS", "문자 메시지 SMS 0",
                  "2024년 11원 1일 오후 8,47", "2023년 101 5입 오전 11.54", "11원 9일 (원) 오후 720", "(오늘) 오전 12:37", "< ("]:
        assert o.is_noise(noise), noise
    for body in ["[Web발신]", "2026년 12/25까지", "문자 메시지 100건 무료", "070-7893-3536", "5G 요금제 안내"]:
        assert not o.is_noise(body), body
    for bar in ["2:15B 78", "2.07B 81", "2:12[ LTE 79", '"II 56 7', "5G (9", "LTE 79"]:
        assert o.is_status_bar(bar), bar
    assert not o.is_status_bar("[Web발신]") and not o.is_status_bar("12:30 회의")
    # 아래가 잘려 폰 비율이 아닌 캡처도: 첫 줄 상태 표시줄 → 발신번호 → 화면 글자를 거르고 본문만 남긴다
    boxes = [(60, 30, 30, "2:15B 78", .9), (60, 166, 30, "+82 1544-2514", .9), (60, 222, 20, "문자 어시지 . SMS", .9),
             (60, 256, 20, "8원 21일 (금) 오후 1.46", .9), (60, 300, 30, "[Web발신]", .9), (60, 340, 30, "적립금 1천원 사용하세요", .9)]
    r = o.assemble(boxes, 960, "test", width=548)
    assert r.sender == "+82 1544-2514" and r.text == "[Web발신]\n적립금 1천원 사용하세요"
    # 말풍선만 자른 캡처의 본문은 그대로 둔다
    r = o.assemble([(20, 20, 30, "[Web발신]", .9), (20, 60, 30, "소액투자 방법!", .9)], 100, "test", width=443)
    assert r.sender is None and r.text == "[Web발신]\n소액투자 방법!"
