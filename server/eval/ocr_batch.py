"""캡처 이미지 폴더를 한 번에 OCR 해서 CSV로 저장한다 (채린 OCR 평가용).

사용법 (server 폴더에서)
  python eval/ocr_batch.py 캡처폴더
  python eval/ocr_batch.py 캡처폴더 --answers 정답.csv --out ocr_results.csv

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
  url_ok          정답 속 링크 도메인이 인식 결과에도 그대로 있는지 (정답에 링크가 있을 때)

엔진은 서버와 같다: 환경변수 OCR_ENGINE (기본 easyocr). 엑셀에서 한글이 깨지지 않게 UTF-8 BOM으로 저장한다.
"""
import argparse
import csv
import re
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent))

import ocr_engine  # noqa: E402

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


def run(folder: Path, answers: dict[str, str]) -> list[dict]:
    rows = []
    for path in sorted(folder.iterdir()):
        if not path.is_file():
            continue
        row = {"file": path.name, "status": "", "engine": ocr_engine.ENGINE, "ocr_confidence": "", "sender": "",
               "ocr_text": "", "answer_text": answers.get(path.name, ""), "cer": "", "url_ok": ""}
        if path.suffix.lower() not in IMAGE_EXT:
            row["status"] = "unsupported"
        else:
            try:
                r = ocr_engine.read_text(path.read_bytes())
                row.update(engine=r.engine, ocr_confidence=r.confidence, sender=r.sender or "", ocr_text=r.text)
                row["status"] = "empty" if not r.text.strip() else "partial" if r.confidence < LOW_CONFIDENCE else "success"
            except Exception as e:  # 한 장이 실패해도 나머지는 계속 읽는다
                row["status"] = "failed"
                row["ocr_text"] = f"오류: {type(e).__name__}"
        if row["answer_text"] and row["status"] in ("success", "partial", "empty"):
            row["cer"] = cer(row["ocr_text"], row["answer_text"])
            row["url_ok"] = url_ok(row["ocr_text"], row["answer_text"])
        rows.append(row)
        print(f'{row["status"]:<11} {row["file"]}', flush=True)
    return rows


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="캡처 이미지 폴더 → OCR 결과 CSV")
    ap.add_argument("folder", type=Path)
    ap.add_argument("--answers", type=Path, help="정답 CSV (열: file,text)")
    ap.add_argument("--out", type=Path, default=Path("ocr_results.csv"))
    args = ap.parse_args(argv)

    answers = {}
    if args.answers:
        with args.answers.open(encoding="utf-8-sig", newline="") as f:
            answers = {r["file"]: r["text"] for r in csv.DictReader(f)}

    rows = run(args.folder, answers)
    with args.out.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]) if rows else ["file"])
        w.writeheader()
        w.writerows(rows)

    scored = [r for r in rows if r["cer"] != ""]
    print(f"\n{len(rows)}장 → {args.out}")
    for st in ("success", "partial", "empty", "failed", "unsupported"):
        n = sum(r["status"] == st for r in rows)
        if n:
            print(f"  {st}: {n}")
    if scored:
        print(f"  평균 CER: {sum(r['cer'] for r in scored) / len(scored):.3f} ({len(scored)}장)")
        with_url = [r for r in scored if r["url_ok"]]
        if with_url:
            print(f"  링크 도메인 정확: {sum(r['url_ok'] == 'yes' for r in with_url)}/{len(with_url)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
