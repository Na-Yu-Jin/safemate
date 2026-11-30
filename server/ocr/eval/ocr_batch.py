"""캡처 이미지 폴더를 한 번에 OCR 해서 CSV로 저장한다 (채린 OCR 평가용).

사용법 (server 폴더에서)
  python ocr/eval/ocr_batch.py 캡처폴더
  python ocr/eval/ocr_batch.py 캡처폴더 --answers 정답.csv --out ocr_results.csv

정답.csv (선택): 열 이름 file,text — file 은 이미지 파일 이름, text 는 사람이 옮겨 적은 원래 문자.
있으면 글자 오류율(CER)을 함께 계산한다.

출력 열
  file            이미지 파일 이름 (원본 이미지는 복사·저장하지 않는다)
  status          success / partial(신뢰도 0.6 미만) / empty(글자 없음) / failed(읽기 오류) / unsupported(이미지 아님)
  engine          easyocr / google / mock
  ocr_confidence  OCR 신뢰도 0~1 (탐지 모델의 score 와 다른 값)
  sender          캡처 위쪽에서 찾은 발신번호
  ocr_text        인식한 문자
  answer_text     정답 문자 (정답.csv 가 있을 때)
  cer             글자 오류율 = 편집 거리 / 정답 글자 수 (공백 무시, 정답이 있을 때)
  url_ok          정답 속 링크 도메인이 인식 결과에도 그대로 있는지 (정답에 링크가 있을 때) — 엄격
  url_loose       점·슬래시·공백을 빼고 보면 도메인 글자가 순서대로 다 있는지 — 느슨 ('sw run' 도 맞음)
                  url_ok 는 "도메인을 그대로 판정에 쓸 수 있나", url_loose 는 "사람이 보면 알아볼 만큼 읽혔나"

엔진은 서버와 같다: 환경변수 OCR_ENGINE (기본 easyocr). 엑셀에서 한글이 깨지지 않게 UTF-8 BOM으로 저장한다.

개선 전후 비교 (같은 사진, 같은 정답으로)
  python ocr/eval/ocr_batch.py 캡처폴더 --answers 정답.csv --compare
  → baseline(예전 처리: 1600px 축소, 재인식·다크모드·링크 줄 잇기 없음) 과 full(지금 서버 설정) 의
    평균 CER·링크 도메인 일치율·상태 분포를 나란히 보여 주고 ocr_results_baseline.csv / ocr_results_full.csv 로 저장한다.
"""
import argparse
import csv
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent))  # server 폴더

import ocr as ocr_engine  # noqa: E402

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".heic"}
LOW_CONFIDENCE = 0.6  # 앱의 '일부만 읽혔을 수 있어요' 기준과 같다
DOMAIN = re.compile(r"(?:https?://)?((?:[a-z0-9-]+\.)+[a-z]{2,})", re.I)


def edit_distance(a: str, b: str) -> int:
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def cer(pred: str, answer: str) -> float:
    p, a = re.sub(r"\s", "", pred), re.sub(r"\s", "", answer)
    return round(edit_distance(p, a) / max(len(a), 1), 4)


def url_ok(pred: str, answer: str) -> str:
    domains = {d.lower() for d in DOMAIN.findall(answer)}
    if not domains:
        return ""
    found = {d.lower() for d in DOMAIN.findall(pred)}
    return "yes" if domains <= found else "no"


def _alnum(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


def url_loose(pred: str, answer: str) -> str:
    domains = {d.lower() for d in DOMAIN.findall(answer)}
    if not domains:
        return ""
    p = _alnum(pred)
    return "yes" if all(_alnum(d) in p for d in domains) else "no"


def run(folder: Path, answers: dict[str, str], opts: dict | None = None) -> list[dict]:
    rows = []
    for path in sorted(folder.iterdir()):
        if not path.is_file():
            continue
        row = {"file": path.name, "status": "", "engine": ocr_engine.ENGINE, "ocr_confidence": "", "sender": "",
               "ocr_text": "", "answer_text": answers.get(path.name, ""), "cer": "", "url_ok": "", "url_loose": ""}
        if path.suffix.lower() not in IMAGE_EXT:
            row["status"] = "unsupported"
        else:
            try:
                r = ocr_engine.read_text(path.read_bytes(), opts)
                row.update(engine=r.engine, ocr_confidence=r.confidence, sender=r.sender or "", ocr_text=r.text)
                row["status"] = "empty" if not r.text.strip() else "partial" if r.confidence < LOW_CONFIDENCE else "success"
            except Exception as e:  # 한 장이 실패해도 나머지는 계속 읽는다
                row["status"] = "failed"
                row["ocr_text"] = f"오류: {type(e).__name__}"
        if row["answer_text"] and row["status"] in ("success", "partial", "empty"):
            row["cer"] = cer(row["ocr_text"], row["answer_text"])
            row["url_ok"] = url_ok(row["ocr_text"], row["answer_text"])
            row["url_loose"] = url_loose(row["ocr_text"], row["answer_text"])
        rows.append(row)
        print(f'{row["status"]:<11} {row["file"]}', flush=True)
    return rows


def summary(rows: list[dict]) -> dict:
    scored = [r for r in rows if r["cer"] != ""]
    with_url = [r for r in scored if r["url_ok"]]
    return {
        "n": len(rows),
        **{st: sum(r["status"] == st for r in rows) for st in ("success", "partial", "empty", "failed", "unsupported")},
        "cer": round(sum(r["cer"] for r in scored) / len(scored), 4) if scored else None,
        "url_ok": f"{sum(r['url_ok'] == 'yes' for r in with_url)}/{len(with_url)}" if with_url else None,
        "url_loose": f"{sum(r['url_loose'] == 'yes' for r in with_url)}/{len(with_url)}" if with_url else None,
        "sender": f"{sum(bool(r['sender']) for r in rows)}/{len(rows)}",
    }


def save(rows: list[dict], out: Path) -> None:
    with out.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]) if rows else ["file"])
        w.writeheader()
        w.writerows(rows)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="캡처 이미지 폴더 → OCR 결과 CSV")
    ap.add_argument("folder", type=Path)
    ap.add_argument("--answers", type=Path, help="정답 CSV (열: file,text)")
    ap.add_argument("--out", type=Path, default=Path("ocr_results.csv"))
    ap.add_argument("--compare", action="store_true", help="예전 처리(baseline)와 지금 처리(full)를 같은 사진으로 비교")
    ap.add_argument("--ablate", action="store_true", help="--compare 에 더해 개선 항목을 하나씩 끈 결과도 본다 (어느 항목이 도움이 되는지)")
    args = ap.parse_args(argv)

    answers = {}
    if args.answers:
        with args.answers.open(encoding="utf-8-sig", newline="") as f:
            answers = {r["file"]: r["text"] for r in csv.DictReader(f)}

    runs = {"baseline": ocr_engine.BASELINE_OPTS, "full": ocr_engine.DEFAULT_OPTS} if args.compare or args.ablate else {"": None}
    if args.ablate:
        runs.update({f"no_{k}": {**ocr_engine.DEFAULT_OPTS, k: False} for k in ocr_engine.DEFAULT_OPTS})
    results = {}
    for name, opts in runs.items():
        if name:
            print(f"\n== {name} ==")
        rows = run(args.folder, answers, opts)
        out = args.out.with_name(f"{args.out.stem}_{name}{args.out.suffix}") if name else args.out
        save(rows, out)
        results[name or "result"] = summary(rows)
        print(f"{len(rows)}장 → {out}")

    print()
    for name, sm in results.items():
        line = f"[{name}] " + " · ".join(f"{k} {v}" for k, v in sm.items() if v not in (0, None))
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
