"""OCR 링크 도메인 매칭 개선 평가 (전/후 비교 + 음성 대조).

문제: EasyOCR 가 URL 의 '.' 을 공백/누락으로, '/' 를 'l' 로 읽어서
      ocr_batch.py 의 url_ok(정확 일치)가 링크 있는 문자 9장 중 2장만 통과했다.
후보 개선: OCR 텍스트와 도메인을 모두 [영문+숫자]만 남기고 소문자로 만든 뒤 포함 여부로 비교.

이 스크립트는 서비스 코드를 바꾸지 않는다. '이 규칙이 얼마나 나아지고 얼마나 위험한지'만 잰다.

사용:
    python eval/ocr_link_eval.py ocr_results_easyocr.csv
    python eval/ocr_link_eval.py ocr_results_easyocr.csv --per-file

읽는 CSV 열: file, ocr_text, answer_text, url_ok (ocr_batch.py 출력).
주의: 결과 CSV 에는 실제 문자 원문이 들어 있으므로 레포에 커밋하지 말 것.

한계 (결과 해석 전에 반드시 읽을 것)
  1) 규칙은 실패 사례를 본 뒤에 만들었고 같은 20장에서 잰 값이라 낙관적이다.
  2) '도메인 글자가 OCR 텍스트에 들어 있는가'만 본다. kt.com 과 kt-com.xyz 같은
     비슷한 가짜 도메인은 구분하지 못한다(오히려 통과시킬 수 있음).
  3) t.ly 처럼 짧은 도메인은 알파벳 4~5자 안팎이라 우연히 맞을 수 있다(음성 대조 참고).
"""
from __future__ import annotations

import argparse
import csv
import re
import sys

DOMAIN = re.compile(r"(?:https?://)?((?:[a-z0-9-]+\.)+[a-z]{2,})", re.I)


def answer_domains(answer_text: str) -> list[str]:
    """정답 문장에서 영문 도메인만 뽑는다(한글 문장 속 마침표 오검출 방지)."""
    out = []
    for d in DOMAIN.findall(answer_text or ""):
        d = d.lower()
        if re.fullmatch(r"[a-z0-9.-]+", d) and d not in out:
            out.append(d)
    return out


def squash(s: str) -> str:
    return re.sub(r"[^0-9a-z]", "", (s or "").lower())


def domain_match_loose(ocr_text: str, domains: list[str]) -> bool:
    """후보 규칙: 모든 도메인의 영문+숫자 글자열이 OCR 텍스트(영문+숫자만)에 들어 있으면 통과."""
    o = squash(ocr_text)
    return bool(domains) and all(squash(d) in o for d in domains)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("results", help="ocr_batch.py 결과 CSV")
    ap.add_argument("--per-file", action="store_true")
    args = ap.parse_args()

    with open(args.results, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))

    link_rows = []
    for r in rows:
        ds = answer_domains(r.get("answer_text", ""))
        if ds:
            link_rows.append((r, ds))
    if not link_rows:
        print("링크가 있는 문자가 없음")
        return 1

    n = len(link_rows)
    exact = sum(r.get("url_ok") == "yes" for r, _ in link_rows)
    loose = sum(domain_match_loose(r["ocr_text"], ds) for r, ds in link_rows)

    if args.per_file:
        print(f"{'file':<10}{'도메인':<34}{'정확일치':<8}{'느슨한 매칭'}")
        for r, ds in link_rows:
            print(f"{r['file']:<10}{', '.join(ds)[:32]:<34}{'O' if r.get('url_ok')=='yes' else 'X':<8}"
                  f"{'O' if domain_match_loose(r['ocr_text'], ds) else 'X'}")
        print()

    # 음성 대조: 다른 문자의 OCR 텍스트에서 이 도메인이 (정답에 없는데) 우연히 맞는가
    fp = tot = 0
    fp_list = []
    ans_map = {r["file"]: set(answer_domains(r.get("answer_text", ""))) for r in rows}
    for r, ds in link_rows:
        for d in ds:
            for g in rows:
                if g["file"] == r["file"]:
                    continue
                tot += 1
                if squash(d) in squash(g["ocr_text"]):
                    # 상대 문자의 정답 도메인 안에 이 도메인이 실제로 들어 있으면(예: kt.com ⊂ fido.kt.com) 오탐이 아님
                    if any(d in other for other in ans_map[g["file"]]):
                        continue
                    fp += 1
                    fp_list.append((d, g["file"]))

    print(f"링크가 있는 문자: {n}장")
    print(f"{'정확 일치 (ocr_batch.py url_ok)':<34}{exact}/{n}")
    print(f"{'느슨한 매칭 (영문+숫자만 비교)':<32}{loose}/{n}")
    print(f"음성 대조(다른 문자에서 우연 일치): {fp}/{tot}" + (f"  {fp_list}" if fp_list else ""))
    print("\n※ 규칙을 실패 사례를 본 뒤 만들어 같은 20장에서 잰 값이므로 낙관적이다. "
          "비슷한 가짜 도메인(kt-com.xyz 등)은 구분하지 못한다.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
