"""캡처 사진으로 "원문으로 판정" vs "캡처(OCR)로 판정"을 비교한다 (보고서 4.3 "분류기 단독 vs OCR 포함").

서버를 켤 필요 없다. 서버와 같은 코드(server/ocr, server/detect)를 직접 불러서 앱이 받는 것과 같은 결과를 낸다.
캡처·결과 CSV 에는 실제 문자가 들어 있으므로 저장소 밖 폴더에 두고 GitHub 에 올리지 않는다 (*.csv 는 .gitignore).

사용법 (server 폴더에서, 가상환경 켠 상태)
  1단계  python ocr/eval/eval_pipeline.py 캡처폴더 --draft
         → 캡처폴더/labels.csv : file, label(빈칸), text(OCR 이 읽은 글자), sender
         엑셀로 열어서  label 에 스미싱 1 / 정상 0  을 적고, text 의 틀린 글자를 고쳐 원문으로 만든다.
         (판정과 상관없는 사진은 label 을 비워 두면 건너뛴다)
  2단계  python ocr/eval/eval_pipeline.py 캡처폴더 --labels 캡처폴더/labels.csv
         → 캡처폴더/pipeline_results.csv  + 화면에 요약 표
  (선택) --train 학습데이터.csv  : 학습 데이터(text 열)와 똑같은 문자가 섞였는지 표시 (섞이면 점수가 부풀려짐)

판정은 서버와 같다: 링크·전화번호 → [URL]·[PHONE], M4b 시드 42, 온도 보정 후 3구간
  (detect/hold_band.json: 정상 / 주의 필요 / 스미싱 의심). 모델 파일이 없으면 시작할 때 알려 주고 멈춘다.
"""
import argparse
import csv
import statistics
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent))  # server 폴더
sys.path.insert(0, str(HERE))

import ocr as ocr_engine  # noqa: E402
from detect import detector  # noqa: E402
from ocr_batch import IMAGE_EXT, cer, url_loose, url_ok  # noqa: E402

VERDICTS = ["smishing", "suspicious", "safe"]
KO = {"smishing": "스미싱 의심", "suspicious": "주의 필요", "safe": "위험 낮음"}


def images(folder: Path) -> list[Path]:
    return sorted(p for p in folder.iterdir() if p.suffix.lower() in IMAGE_EXT)


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(rows: list[dict], path: Path) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as f:  # 엑셀에서 한글이 깨지지 않게 BOM
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)


def ocr_one(path: Path):
    t0 = time.perf_counter()
    r = ocr_engine.read_text(path.read_bytes())
    return r, time.perf_counter() - t0


def judge(text: str, sender: str = ""):
    t0 = time.perf_counter()
    d = detector.detect(text, sender)
    return d, time.perf_counter() - t0


def norm(s: str) -> str:
    return " ".join(str(s or "").split())


def parse_label(v: str) -> int | None:
    v = str(v or "").strip().lower()
    if v in ("1", "스미싱", "smishing", "y", "yes"): return 1
    if v in ("0", "정상", "normal", "safe", "n", "no"): return 0
    return None


def draft(folder: Path) -> int:
    rows = []
    for p in images(folder):
        r, sec = ocr_one(p)
        rows.append({"file": p.name, "label": "", "text": r.text, "sender": r.sender or ""})
        print(f"{p.name}: {len(r.text)}자, {sec:.1f}초")
    if not rows:
        print("사진이 없어요:", folder); return 1
    out = folder / "labels.csv"
    write_csv(rows, out)
    print(f"\n{len(rows)}장 → {out}\n엑셀로 열어 label(스미싱 1 / 정상 0)을 채우고 text 의 틀린 글자를 고친 뒤 --labels 로 다시 실행하세요.")
    return 0


def table(rows: list[dict], key: str) -> dict:
    """정답(1/0) × 판정(3구간) 건수와 주요 지표"""
    n = {(lab, v): 0 for lab in (1, 0) for v in VERDICTS}
    for r in rows:
        n[(r["label"], r[key])] += 1
    sm = sum(n[(1, v)] for v in VERDICTS); nm = sum(n[(0, v)] for v in VERDICTS)
    return {
        "n": n, "smishing": sm, "normal": nm,
        "miss": n[(1, "safe")],                                   # 스미싱인데 위험 낮음 (놓침)
        "false_alarm": n[(0, "smishing")],                        # 정상인데 스미싱 의심 (오경고)
        "hold": n[(1, "suspicious")] + n[(0, "suspicious")],      # 주의 필요로 보류
        "recall_warn": (n[(1, "smishing")] + n[(1, "suspicious")]) / sm if sm else None,  # 스미싱에 경고(의심+주의)가 뜬 비율
        "fpr_strict": n[(0, "smishing")] / nm if nm else None,
    }


def print_table(title: str, t: dict) -> None:
    pct = lambda x: "-" if x is None else f"{x * 100:.1f}%"  # noqa: E731
    print(f"\n[{title}]")
    print(f"{'':10}{'스미싱 의심':>10}{'주의 필요':>10}{'위험 낮음':>10}")
    for lab, name in ((1, f"스미싱 {t['smishing']}"), (0, f"정상 {t['normal']}")):
        print(f"{name:10}" + "".join(f"{t['n'][(lab, v)]:>10}" for v in VERDICTS))
    total = t["smishing"] + t["normal"]
    print(f"놓친 스미싱 {t['miss']}건 · 정상을 스미싱으로 {t['false_alarm']}건 · 주의 필요 {t['hold']}건"
          f"({pct(t['hold'] / total if total else None)}) · 스미싱 경고율 {pct(t['recall_warn'])} · 정상 오경고율 {pct(t['fpr_strict'])}")


def evaluate(folder: Path, labels: Path, out: Path, train: Path | None) -> int:
    detector.load()
    if not detector.enabled():
        print("탐지 모델이 없어 예시 규칙(mock)으로만 판정됩니다. 저장소 맨 위에서 git lfs pull 후 다시 실행하세요.")
        return 2
    seen = set()
    if train:
        seen = {norm(r.get("text", "")) for r in read_csv(train)}
    rows = []
    for lab in read_csv(labels):
        y = parse_label(lab.get("label"))
        p = folder / lab["file"]
        if y is None or not p.exists():
            continue
        r, ocr_sec = ocr_one(p)
        text = lab.get("text") or ""
        d_txt, _ = judge(text)
        d_ocr, det_sec = judge(r.text, r.sender or "")
        rows.append({
            "file": p.name, "label": y,
            "verdict_text": d_txt.verdict, "score_text": d_txt.score,
            "verdict_ocr": d_ocr.verdict, "score_ocr": d_ocr.score,
            "same": "yes" if d_txt.verdict == d_ocr.verdict else "no",
            "cer": cer(r.text, text) if text else "",
            "url_ok": url_ok(r.text, text) if text else "", "url_loose": url_loose(r.text, text) if text else "",
            "ocr_confidence": round(r.confidence, 3), "ocr_sec": round(ocr_sec, 2), "detect_sec": round(det_sec, 3),
            "in_train": ("yes" if norm(text) in seen else "no") if train else "",
            "text": text, "ocr_text": r.text,
        })
        print(f"{p.name}: 원문 {KO[d_txt.verdict]} / 캡처 {KO[d_ocr.verdict]}  (OCR {ocr_sec:.1f}초)")
    if not rows:
        print("label 이 채워진 줄이 없어요:", labels); return 1
    write_csv(rows, out)

    print(f"\n=== {len(rows)}장 (모델 {detector.name()}, 보류 구간 {detector.hold_band()}) ===")
    print_table("분류기 단독: 사람이 확인한 원문으로 판정", table(rows, "verdict_text"))
    print_table("OCR 포함: 캡처를 OCR 로 읽어 판정 (앱과 같은 흐름)", table(rows, "verdict_ocr"))
    same = sum(r["same"] == "yes" for r in rows)
    print(f"\n원문 판정 = 캡처 판정: {same}/{len(rows)} ({same / len(rows) * 100:.1f}%)")
    flips = [r for r in rows if r["same"] == "no"]
    for r in flips:
        print(f"  바뀐 사진 {r['file']}: {KO[r['verdict_text']]} → {KO[r['verdict_ocr']]} (CER {r['cer']})")
    cers = [r["cer"] for r in rows if r["cer"] != ""]
    if cers:
        links = [r for r in rows if r["url_ok"] in ("yes", "no")]
        ok = sum(r["url_ok"] == "yes" for r in links); loose = sum(r["url_loose"] == "yes" for r in links)
        print(f"OCR 글자 오류율(CER) 평균 {statistics.mean(cers):.3f} · 중앙값 {statistics.median(cers):.3f}"
              + (f" · 링크 정확 {ok}/{len(links)}, 느슨 {loose}/{len(links)}" if links else ""))
    print(f"처리 시간 평균: OCR {statistics.mean(r['ocr_sec'] for r in rows):.2f}초/장 · 판정 {statistics.mean(r['detect_sec'] for r in rows):.3f}초/건")
    if train:
        dup = sum(r["in_train"] == "yes" for r in rows)
        print(f"학습 데이터와 같은 문자: {dup}장" + (" → 이 사진들은 빼고 보고하세요 (점수가 부풀려짐)" if dup else ""))
    print(f"\n자세한 결과: {out}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="캡처 → OCR → 판정 파이프라인 평가 (원문 판정과 비교)")
    ap.add_argument("folder", help="캡처 사진 폴더")
    ap.add_argument("--draft", action="store_true", help="1단계: OCR 결과로 labels.csv 초안 만들기")
    ap.add_argument("--labels", help="2단계: 채운 labels.csv (file,label,text)")
    ap.add_argument("--out", help="결과 CSV (기본: 캡처폴더/pipeline_results.csv)")
    ap.add_argument("--train", help="학습 데이터 CSV (text 열) — 겹치는 문자 표시")
    a = ap.parse_args(argv)
    folder = Path(a.folder)
    if a.draft:
        return draft(folder)
    if not a.labels:
        ap.error("--draft 또는 --labels 중 하나가 필요해요")
    return evaluate(folder, Path(a.labels), Path(a.out) if a.out else folder / "pipeline_results.csv",
                    Path(a.train) if a.train else None)


if __name__ == "__main__":
    sys.exit(main())
