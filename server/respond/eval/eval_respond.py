"""대응 안내(/respond) 평가: 작업성공률 · 오절차비율 · 필수절차 누락률.

사용법 (server 폴더에서)
  python respond/eval/build_cases.py                           # 정답표 respond_cases.json 다시 만들기 (RULES 를 고쳤을 때만)
  python respond/eval/eval_respond.py                          # 지금 코드(수빈님 DB)의 /respond 평가
  python respond/eval/eval_respond.py -v                       # 케이스별 결과까지
  python respond/eval/eval_respond.py --url http://127.0.0.1:8000   # 켜 둔 서버의 /respond 평가 (LLM Response Agent 붙인 뒤 비교)

지표
  작업성공률  = 아래 검사를 모두 통과한 케이스 비율
                · 필수 절차를 모두 안내 (누락 없음)
                · 오절차 없음 (금지 절차, 또는 정답표 어디에도 없는 절차)
                · 필요한 전화 버튼이 모두 있고, 돈이 빠져나갔으면 112 버튼과 지급정지 절차가 맨 앞
                  (앱을 설치했으면 '통신 차단'만 지급정지보다 앞에 와도 됨 — 전화 가로채기 앱 때문)
                · '지금 할 일'이 '오늘 안에 할 일'보다 앞
                · '모르겠어요'로 답한 개수만큼 상황 칩에 '?' 표시, 전부 '아니요'면 상황이 '피해 없음' 하나
  오절차비율  = 안내한 절차 중 오절차의 비율
  누락률      = 정답표의 필수 절차 중 안내하지 않은 비율
"""
import argparse
import json
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent.parent))  # server 폴더


def call_local(state):
    from main import respond_steps
    from schemas import UserStatus
    return respond_steps(UserStatus(**state)).model_dump()


def call_http(url):
    def f(state):
        req = urllib.request.Request(url.rstrip("/") + "/respond", data=json.dumps(state).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    return f


def first_problem(c: dict, got: list[str]) -> list[str]:
    """first_step 앞에는 may_precede_first 에 있는 절차만 올 수 있다"""
    if not c["first_step"]:
        return []
    if c["first_step"] not in got:
        return [f"{c['first_step']} 없음"]
    before = got[:got.index(c["first_step"])]
    return [b for b in before if b not in c.get("may_precede_first", [])]


def check(c: dict, res: dict) -> dict:
    got = [s["id"] for s in res["steps"]]
    when = [s.get("when") for s in res["steps"]]
    calls = [x["number"] for x in res["calls"]]
    ok_set = set(c["required"]) | set(c["allowed"])
    problems = {
        "누락": [r for r in c["required"] if r not in got],
        "오절차": [g for g in got if g in c["forbidden"] or g not in ok_set],
        "전화누락": [n for n in c["required_calls"] if n not in calls],
        "첫절차": first_problem(c, got),
        "첫전화": calls[:1] if c["first_call"] and calls[:1] != [c["first_call"]] else [],
        "순서": ["today 뒤에 now"] if "today" in when and "now" in when[when.index("today"):] else [],
        "상황표시": [],
    }
    marks = sum(x.endswith("?") for x in res["situation"])
    if marks != c["unknown_marks"]:
        problems["상황표시"].append(f"'?' {marks}개 (정답 {c['unknown_marks']}개)")
    if c["no_damage"] and res["situation"] != ["피해 없음"]:
        problems["상황표시"].append(f"{res['situation']} (정답 ['피해 없음'])")
    return {"got": got, "problems": {k: v for k, v in problems.items() if v}}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url")
    ap.add_argument("--verbose", "-v", action="store_true")
    args = ap.parse_args(argv)
    respond = call_http(args.url) if args.url else call_local
    cases = json.loads((HERE / "respond_cases.json").read_text(encoding="utf-8"))

    ok = out_steps = wrong_steps = req_total = req_missed = 0
    fails = []
    for c in cases:
        r = check(c, respond(c["state"]))
        p = r["problems"]
        out_steps += len(r["got"]); wrong_steps += len(p.get("오절차", []))
        req_total += len(c["required"]); req_missed += len(p.get("누락", []))
        ok += not p
        if p:
            fails.append((c["id"], p))
        if args.verbose:
            print(f'{c["id"]:<26} {"성공" if not p else "실패"}  안내 {len(r["got"])}개  {p or ""}')

    n = len(cases)
    print(f"케이스 {n}개")
    print(f"작업성공률   {ok / n:.1%}  ({ok}/{n})")
    print(f"오절차비율   {wrong_steps / max(out_steps, 1):.1%}  ({wrong_steps}/{out_steps})")
    print(f"필수 누락률  {req_missed / max(req_total, 1):.1%}  ({req_missed}/{req_total})")
    for f in fails:
        print("  실패:", f)
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
