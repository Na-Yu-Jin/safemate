"""서버 전처리가 학습 데이터와 같은지 확인

    python detect/eval/check_preprocess.py kor_smishing_model_ready.csv [--show 20]

CSV 의 raw 열에 preprocess_for_model 을 적용한 결과가 text 열과 글자 하나까지 같은지 센다.
다른 문장은 원인을 [URL]·[PHONE] 개수 차이 / 그 밖의 차이로 나눠 보여 준다.
'그 밖의 차이'가 많으면 학습 데이터를 만들 때 공백 정리·태그 처리 같은 다른 단계가 있었다는 뜻이다.
"""
import argparse
import csv
import difflib
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))  # server 폴더
from detect.preprocess import preprocess_for_model  # noqa: E402


def cause(mine: str, gold: str) -> str:
    out = []
    for tok in ("[URL]", "[PHONE]"):
        a, b = mine.count(tok), gold.count(tok)
        if a != b:
            out.append(f"{tok} 서버 {a} / 학습 {b}")
    return ", ".join(out) or "그 밖의 차이"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("csv")
    ap.add_argument("--show", type=int, default=15)
    a = ap.parse_args()

    with open(a.csv, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    assert rows and {"raw", "text"} <= set(rows[0]), "raw, text 열이 있어야 합니다"

    bad, causes = [], Counter()
    for r in rows:
        mine = preprocess_for_model(r["raw"])
        if mine != r["text"]:
            c = cause(mine, r["text"])
            causes["URL 개수" if "[URL]" in c else "PHONE 개수" if "[PHONE]" in c else c] += 1
            bad.append((c, r["raw"], mine, r["text"]))

    n = len(rows)
    print(f"일치 {n - len(bad)}/{n} ({(n - len(bad)) / n:.1%})")
    print("불일치 원인:", dict(causes))
    for c, raw, mine, gold in bad[: a.show]:
        print("\n---", c)
        print("원문 :", raw[:160])
        print("서버 :", mine[:160])
        print("학습 :", gold[:160])
        diff = [d for d in difflib.ndiff([mine], [gold]) if d[:1] in "?"]
        if diff:
            print("      ", diff[0][2:162].rstrip())


if __name__ == "__main__":
    main()
