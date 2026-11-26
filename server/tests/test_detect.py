from detect.preprocess import preprocess_for_model as pp
from detect import detector


def test_url_variants():
    assert pp("확인 https://bit.ly/3xYz 바랍니다") == "확인 [URL] 바랍니다"
    assert pp("www.naver.com 접속") == "[URL] 접속"
    assert pp("han.gl/aBc12 클릭") == "[URL] 클릭"
    assert pp("주소 cj-delivery.kr/track?id=1") == "주소 [URL]"


def test_phone_variants():
    assert pp("문의 010-1234-5678") == "문의 [PHONE]"
    assert pp("문의 01012345678") == "문의 [PHONE]"
    assert pp("고객센터 1588-1234") == "고객센터 [PHONE]"
    assert pp("02-123-4567로 연락") == "[PHONE]로 연락"


def test_keeps_other_text():
    s = "[Web발신] 고객님 택배가 도착했습니다. 금액 12,000원"
    assert pp(s) == s
    assert pp("이메일 a@b.com") == "이메일 a@b.com"  # 이메일은 URL 로 바꾸지 않는다


def test_url_before_phone():
    # URL 안의 숫자가 [PHONE] 으로 먼저 바뀌지 않아야 한다
    assert pp("http://x.kr/01012345678") == "[URL]"


def test_hold_band_verdicts():
    band = (0.2, 0.8)  # p ≥ hi 스미싱, lo ≤ p < hi 보류, p < lo 정상
    assert detector.to_response(0.81, band).verdict == "smishing"
    assert detector.to_response(0.8, band).verdict == "smishing"
    assert detector.to_response(0.79, band).verdict == "suspicious"
    assert detector.to_response(0.5, band).verdict == "suspicious"
    assert detector.to_response(0.2, band).verdict == "suspicious"
    assert detector.to_response(0.19, band).verdict == "safe"
    assert detector.to_response(0.9, band).level == "high"


def test_choose_hold_band_3_percent(tmp_path):
    import csv
    import json
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).parent.parent / "detect" / "eval"))
    import choose_hold_band as c
    probs = [i / 199 for i in range(200)]  # valid 200건 → 3% = 6건
    f = tmp_path / "pred.csv"
    with f.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh); w.writerow(["text", "label", "group_id", "split", "prob"])
        for i, p in enumerate(probs):
            w.writerow([f"t{i}", int(p >= 0.5), i, "valid", p])
        w.writerow(["x", 1, 999, "test", 0.5])  # test 는 구간 선택에 쓰지 않는다
    out = tmp_path / "band.json"
    assert c.main([str(f), "--out", str(out)]) == 0
    b = json.loads(out.read_text(encoding="utf-8"))
    assert b["valid"]["held"] == 6 and b["rate"] == 0.03
    assert b["lo"] < 0.5 < b["hi"]


def test_mock_when_no_model(monkeypatch):
    # 모델을 받은 노트북에서도 "모델이 없을 때"를 흉내 내서 확인한다
    monkeypatch.setattr(detector, "MODEL_DIR", "")
    assert not detector.enabled()
    assert detector.detect("택배 주소 확인 http://a.kr/x").model == "mock-rule"


def test_repo_model_lfs_pointer_falls_back(tmp_path, monkeypatch):
    """git lfs 없이 받으면 model.safetensors 가 작은 안내 파일 → mock 규칙으로 돌고 이유를 알려 준다"""
    from detect import detector
    folder = tmp_path / "model" / "best_model_seed42"
    folder.mkdir(parents=True)
    (folder / "model.safetensors").write_text("version https://git-lfs.github.com/spec/v1\noid sha256:abc\nsize 442502744\n")
    monkeypatch.setattr(detector, "REPO_MODEL_DIR", str(folder))
    monkeypatch.setattr(detector, "ENV_MODEL_DIR", "")
    d, why = detector._resolve_model_dir()
    assert d == "" and "git lfs pull" in why
    (folder / "model.safetensors").write_bytes(b"0" * 20_000)  # 진짜 모델 크기(흉내)
    assert detector._resolve_model_dir() == (str(folder), "")


def test_temperature_calibration():
    """온도 보정: T=1 이면 softmax 와 같고, T>1 이면 확률이 0.5 쪽으로 당겨진다 (순서는 그대로)"""
    import math
    p1 = detector.prob_from_logits(-2.0, 3.0, temperature=1.0)
    assert abs(p1 - 1 / (1 + math.exp(-5))) < 1e-12
    p2 = detector.prob_from_logits(-2.0, 3.0, temperature=1.71)
    assert 0.5 < p2 < p1
    assert detector.prob_from_logits(0.0, -800.0, temperature=1.0) == 0.0  # 큰 값에서도 넘치지 않음


def test_hold_band_file_with_temperature(tmp_path, monkeypatch):
    """hold_band.json 에 temperature 를 적으면 서버가 같은 T 로 보정한다 (채린 모델 검증 7절 방식)"""
    import json
    f = tmp_path / "hold_band.json"
    f.write_text(json.dumps({"rate": 0.03, "lo": 0.005, "hi": 0.99, "temperature": 1.71}), encoding="utf-8")
    monkeypatch.setattr(detector, "HOLD_BAND_FILE", str(f))
    monkeypatch.delenv("SAFEMATE_TEMPERATURE", raising=False)
    monkeypatch.delenv("SAFEMATE_HOLD_LO", raising=False)
    assert detector._load_band() == ((0.005, 0.99), 1.71)
    f.write_text(json.dumps({"lo": 0.2, "hi": 0.8}), encoding="utf-8")  # temperature 없으면 1
    assert detector._load_band() == ((0.2, 0.8), 1.0)


def test_current_hold_band_matches_model_team_doc():
    """detect/hold_band.json = 태경 3구간 판정 (최종 모델, T 1.71): 보정 전 확률 0.0064 / 0.915 가 경계"""
    import math
    (lo, hi), t = detector._load_band()
    assert (lo, hi, t) == (0.05, 0.8, 1.71)
    raw = lambda p: detector.prob_from_logits(0.0, math.log(p / (1 - p)), temperature=t)  # noqa: E731
    assert detector.to_response(raw(0.0060), (lo, hi)).verdict == "safe"
    assert detector.to_response(raw(0.0070), (lo, hi)).verdict == "suspicious"
    assert detector.to_response(raw(0.910), (lo, hi)).verdict == "suspicious"
    assert detector.to_response(raw(0.920), (lo, hi)).verdict == "smishing"
