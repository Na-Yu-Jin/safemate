"""OCR 결과 CSV 채점 (본문 CER 보정판).

ocr_batch.py 가 만든 결과 CSV(file,status,engine,ocr_confidence,sender,ocr_text,
answer_text,cer,url_ok)를 읽어서

  1) 화면 전체 CER  (ocr_batch.py 의 cer 열 그대로)
  2) 본문 CER      (ocr_text 에서 UI 줄을 정규식으로 걸러낸 뒤 다시 계산, '근사치')
  3) 링크 도메인 정확도, 발신번호 추출률
  4) 짧은 문자 / 긴 문자 구간별 요약

을 출력한다. 표준 라이브러리만 사용. ocr_batch.py 는 수정하지 않는다.

사용:
    python eval/ocr_score.py ocr_results_easyocr.csv
    python eval/ocr_score.py ocr_results_easyocr.csv --answers answers.csv --per-file

주의: 결과 CSV 와 answers.csv 에는 실제 문자 원문/발신번호가 들어 있으므로
      레포에 커밋하지 말 것. (요약 숫자만 docs/ocr_eval.md 에)
"""
from __future__ import annotations

import argparse
import csv
import re
import statistics
import sys
from collections import defaultdict

SHORT_LIMIT = 150  # 정답 글자 수(공백 제외)가 이보다 짧으면 '짧은 문자'

# ---- UI 줄 판별 (본문이 아닌 줄) -------------------------------------------
_RE_DIGITS = re.compile(r"^\d{1,3}$")                       # 상태바 숫자
_RE_DATE_LONG = re.compile(r"^\d{4}\s*년\s*\d{1,2}\s*월\s*\d{1,2}\s*일")
_RE_DATE_SHORT = re.compile(r"^.{1,3}\s*(오전|오후)\s*\d{1,2}\s*:\s*\d{2}")
_RE_PHOTO_TS = re.compile(r"^\d{4}\.\d{2}\.\d{2}")          # 사진 타임스탬프
_RE_EMAIL = re.compile(r"^[\w.+-]+@[\w.-]+$")  # 점이 빠진 경우도 허용


def is_ui_line(line: str) -> bool:
    s = line.strip()
    if not s:
        return True
    if _RE_DIGITS.match(s):
        return True
    if "문자 메시지" in s and "SMS" in s:
        return True
    if _RE_DATE_LONG.match(s) or _RE_DATE_SHORT.match(s) or _RE_PHOTO_TS.match(s):
        return True
    if s.endswith(">") and len(s) <= 25 and any(c.isdigit() for c in s):
        return True  # '+82 10-xxxx-xxxx >' 같은 발신자 줄
    if _RE_EMAIL.match(s):
        return True
    return False


def body_text(ocr_text: str) -> str:
    return "\n".join(l for l in (ocr_text or "").splitlines() if not is_ui_line(l))


# ---- CER (ocr_batch.py 와 같은 정의: 공백 제거 편집거리 / 정답 길이) --------
def _strip(s: str) -> str:
    return re.sub(r"\s+", "", s or "")


def edit_distance(a: str, b: str) -> int:
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def cer(pred: str, ref: str) -> float:
    r, p = _strip(ref), _strip(pred)
    return edit_distance(p, r) / len(r) if r else 0.0


def fnum(x: str):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def mean(xs):
    return sum(xs) / len(xs) if xs else float("nan")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("results", help="ocr_batch.py 결과 CSV")
    ap.add_argument("--answers", help="answers.csv (file,text,label) — 라벨별 요약용, 선택")
    ap.add_argument("--per-file", action="store_true", help="파일별 표도 출력")
    args = ap.parse_args()

    with open(args.results, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    labels = {}
    if args.answers:
        with open(args.answers, encoding="utf-8-sig", newline="") as f:
            labels = {r["file"]: r.get("label", "") for r in csv.DictReader(f)}

    recs = []
    for r in rows:
        ref = r.get("answer_text", "")
        recs.append({
            "file": r["file"],
            "n": len(_strip(ref)),
            "full": fnum(r.get("cer")),
            "body": cer(body_text(r.get("ocr_text", "")), ref) if ref else None,
            "url_ok": r.get("url_ok", ""),
            "sender": bool((r.get("sender") or "").strip()),
            "status": r.get("status", ""),
            "label": labels.get(r["file"], ""),
        })

    scored = [x for x in recs if x["body"] is not None and x["full"] is not None]
    if not scored:
        print("채점할 행이 없음 (answer_text 비어 있음?)")
        return 1

    if args.per_file:
        print(f"{'file':<10}{'len':>5}{'전체CER':>9}{'본문CER':>9}  url  sender  label")
        for x in scored:
            print(f"{x['file']:<10}{x['n']:>5}{x['full']:>9.3f}{x['body']:>9.3f}  "
                  f"{x['url_ok'] or '-':<4} {'O' if x['sender'] else 'X':<7} {x['label']}")
        print()

    bodies = [x["body"] for x in scored]
    fulls = [x["full"] for x in scored]
    micro = sum(x["body"] * x["n"] for x in scored) / sum(x["n"] for x in scored)

    print(f"파일 수: {len(scored)}  (status: "
          + ", ".join(f"{k} {v}" for k, v in sorted(_count(x['status'] for x in scored).items())) + ")")
    print()
    print(f"{'지표':<28}{'값':>8}")
    print(f"{'화면 전체 CER (평균)':<26}{mean(fulls):>8.3f}")
    print(f"{'본문 CER 평균':<27}{mean(bodies):>8.3f}")
    print(f"{'본문 CER 중앙값':<26}{statistics.median(bodies):>8.3f}")
    print(f"{'본문 CER 글자수 가중':<25}{micro:>8.3f}")

    for name, grp in (("짧은 문자", [x for x in scored if x["n"] < SHORT_LIMIT]),
                      ("긴 문자", [x for x in scored if x["n"] >= SHORT_LIMIT])):
        if grp:
            print(f"{name + f' {len(grp)}장, 전체→본문':<22}"
                  f"{mean([x['full'] for x in grp]):>6.3f} → {mean([x['body'] for x in grp]):.3f}")

    url_rows = [x for x in scored if x["url_ok"] in ("yes", "no")]
    if url_rows:
        ok = sum(x["url_ok"] == "yes" for x in url_rows)
        print(f"{'링크 도메인 정확':<22}{ok}/{len(url_rows)}")
    sd = sum(x["sender"] for x in scored)
    print(f"{'발신번호 추출 성공':<20}{sd}/{len(scored)}")

    if labels:
        print("\n라벨별 본문 CER (표본이 작아 참고용)")
        g = defaultdict(list)
        for x in scored:
            g[x["label"] or "?"].append(x["body"])
        for k, v in sorted(g.items()):
            print(f"  {k:<18}{len(v):>3}장  {mean(v):.3f}")

    print("\n※ 본문 CER 은 정규식으로 UI 줄(상태바 숫자/날짜/발신자/'문자 메시지 SMS')을 "
          "제거한 근사치.")
    return 0


def _count(it):
    d = defaultdict(int)
    for k in it:
        d[k] += 1
    return d


if __name__ == "__main__":
    sys.exit(main())
