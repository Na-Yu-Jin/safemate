"""보류(suspicious) 구간 lo·hi 를 valid 예측에서 정한다 — 팀 결정: 보류 비율 3%

    python detect/eval/choose_hold_band.py predictions_seed42.csv            (server 폴더에서)
    python detect/eval/choose_hold_band.py predictions_seed42.csv --rate 0.03 --out detect/hold_band.json

입력: 학습 노트북이 저장한 predictions_seed42.csv (열: text, label, group_id, split, prob)
규칙 (모델 보고서 8장: '구간은 valid 에서 정하고 test 는 결정 후 한 번만 적용'):
  1) split == valid 인 행만 쓴다.
  2) |prob - 0.5| 가 작은 순(모델이 가장 덜 확신한 순)으로 round(N × rate) 건을 고른다.
  3) 고른 행의 prob 최솟값 = lo, 최댓값 = hi.  서비스 판정은 p > hi 스미싱, lo ≤ p ≤ hi 보류, p < lo 정상.
출력: detect/hold_band.json — 서버(detector.py)가 시작할 때 읽는다. test 결과는 참고로만 같이 적는다.
"""
import argparse
import csv
import json
import sys
from pathlib import Path

THR = 0.5


def summarize(rows: list[dict], lo: float, hi: float) -> dict:
    held = [r for r in rows if lo <= r["prob"] <= hi]
    kept = [r for r in rows if not (lo <= r["prob"] <= hi)]
    err = lambda rs: sum((r["prob"] >= THR) != (r["label"] == 1) for r in rs)  # noqa: E731
    return {
        "n": len(rows), "held": len(held), "held_rate": round(len(held) / max(len(rows), 1), 4),
        "errors_without_hold": err(rows), "errors_in_confirmed": err(kept),
        "error_rate_confirmed": round(err(kept) / max(len(kept), 1), 4),
        "held_smishing": sum(r["label"] == 1 for r in held), "held_normal": sum(r["label"] == 0 for r in held),
    }


def choose(rows: list[dict], rate: float) -> tuple[float, float]:
    k = max(1, round(len(rows) * rate))
    near = sorted(rows, key=lambda r: abs(r["prob"] - THR))[:k]
    return min(r["prob"] for r in near), max(r["prob"] for r in near)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("predictions", type=Path)
    ap.add_argument("--rate", type=float, default=0.03)
    ap.add_argument("--out", type=Path, default=Path(__file__).resolve().parent.parent / "hold_band.json")
    args = ap.parse_args(argv)

    with args.predictions.open(encoding="utf-8-sig", newline="") as f:
        data = [{"split": r["split"], "label": int(float(r["label"])), "prob": float(r["prob"])} for r in csv.DictReader(f)]
    valid = [r for r in data if r["split"] == "valid"]
    if not valid:
        print("valid 행이 없습니다. split 열을 확인하세요.", file=sys.stderr)
        return 1
    lo, hi = choose(valid, args.rate)
    out = {"rate": args.rate, "lo": round(lo, 6), "hi": round(hi, 6), "rule": "valid 에서 |p-0.5| 가 작은 순 상위 rate",
           "source": args.predictions.name, "valid": summarize(valid, lo, hi)}
    test = [r for r in data if r["split"] == "test"]
    if test:
        out["test_reference_only"] = summarize(test, lo, hi)  # 구간 선택에는 쓰지 않았다
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    v = out["valid"]
    print(f"보류 구간: {lo:.6f} ≤ p ≤ {hi:.6f}")
    print(f"valid {v['n']}건 중 보류 {v['held']}건 ({v['held_rate']:.1%}) · 오류 {v['errors_without_hold']} → 확정 판정 오류 {v['errors_in_confirmed']} ({v['error_rate_confirmed']:.2%})")
    print(f"저장 → {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
