"""다크모드 vs 라이트모드 OCR 결과 비교 (같은 문자를 두 모드로 찍은 짝 비교).

입력: ocr_batch.py 결과 CSV 두 개 (같은 파일명 sms01~sms20 이 양쪽에 있어야 함)
출력: 파일별 본문 CER 비교, 평균 차이, 링크(정확/느슨)와 발신번호 성공 수

같은 서버 폴더(server/eval)의 ocr_score.py, ocr_link_eval.py 를 불러다 쓴다.

사용:
    python eval/ocr_compare_modes.py dark.csv light.csv
    python eval/ocr_compare_modes.py C:\\dev\\ocr_eval\\ocr_results_easyocr.csv C:\\dev\\ocr_eval\\ocr_results_easyocr_light.csv

해석 주의
  - 문자 내용이 같아서 '독립 표본'이 아니다. 화면 모드 영향만 본다(모델 일반화 검증 아님).
  - n=20 소표본이라 평균 차이가 작으면 차이가 없다고 말해야 한다.
  - 결과 CSV 에는 실제 문자 원문이 들어 있으므로 레포에 커밋하지 말 것.
"""
from __future__ import annotations

import argparse
import csv
import os
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ocr_link_eval as L  # noqa: E402
import ocr_score as S  # noqa: E402


def load(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return {r["file"]: r for r in csv.DictReader(f)}


def metrics(r):
    ref = r.get("answer_text", "")
    ds = L.answer_domains(ref)
    return {
        "full": float(r["cer"]) if r.get("cer") not in (None, "") else None,
        "body": S.cer(S.body_text(r.get("ocr_text", "")), ref) if ref else None,
        "url_exact": (r.get("url_ok") == "yes") if ds else None,
        "url_loose": L.domain_match_loose(r.get("ocr_text", ""), ds) if ds else None,
        "sender": bool((r.get("sender") or "").strip()),
        "conf": float(r["ocr_confidence"]) if r.get("ocr_confidence") not in (None, "") else None,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dark")
    ap.add_argument("light")
    args = ap.parse_args()

    dark, light = load(args.dark), load(args.light)
    files = sorted(set(dark) & set(light))
    only = (set(dark) ^ set(light))
    if only:
        print("양쪽에 없는 파일(제외):", ", ".join(sorted(only)))
    if not files:
        print("공통 파일이 없음")
        return 1

    M = {f: (metrics(dark[f]), metrics(light[f])) for f in files}
    print(f"{'file':<10}{'다크 본문CER':>12}{'라이트 본문CER':>14}{'차이(라-다)':>12}  링크(다/라, 정확)  발신번호(다/라)")
    for f in files:
        d, l = M[f]
        yn = lambda v: "-" if v is None else ("O" if v else "X")
        print(f"{f:<10}{d['body']:>12.3f}{l['body']:>14.3f}{l['body'] - d['body']:>+12.3f}  "
              f"{yn(d['url_exact'])}/{yn(l['url_exact']):<14}{yn(d['sender'])}/{yn(l['sender'])}")

    db = [M[f][0]["body"] for f in files]
    lb = [M[f][1]["body"] for f in files]
    diff = [l - d for d, l in zip(db, lb)]
    better = sum(x < -0.005 for x in diff)   # 라이트가 더 좋음
    worse = sum(x > 0.005 for x in diff)
    print("\n요약")
    print(f"  본문 CER 평균       다크 {statistics.mean(db):.3f} / 라이트 {statistics.mean(lb):.3f}  (차이 {statistics.mean(diff):+.3f})")
    print(f"  본문 CER 중앙값     다크 {statistics.median(db):.3f} / 라이트 {statistics.median(lb):.3f}")
    print(f"  파일별 차이(±0.005 초과): 라이트가 더 좋음 {better}장 / 더 나쁨 {worse}장 / 비슷 {len(files) - better - worse}장")
    fr = [M[f][0]["full"] for f in files if M[f][0]["full"] is not None]
    fl = [M[f][1]["full"] for f in files if M[f][1]["full"] is not None]
    if fr and fl:
        print(f"  화면 전체 CER 평균  다크 {statistics.mean(fr):.3f} / 라이트 {statistics.mean(fl):.3f}")
    lk = [f for f in files if M[f][0]["url_exact"] is not None]
    if lk:
        for key, name in (("url_exact", "링크 정확 일치"), ("url_loose", "링크 느슨한 매칭")):
            print(f"  {name:<12}      다크 {sum(M[f][0][key] for f in lk)}/{len(lk)} / 라이트 {sum(M[f][1][key] for f in lk)}/{len(lk)}")
    print(f"  발신번호 추출       다크 {sum(M[f][0]['sender'] for f in files)}/{len(files)} / 라이트 {sum(M[f][1]['sender'] for f in files)}/{len(files)}")
    print("\n※ 같은 문자를 모드만 바꿔 찍은 짝 비교라 독립 표본이 아니다. n=20, 평균 차이가 작으면 '차이 없음'으로 해석.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
