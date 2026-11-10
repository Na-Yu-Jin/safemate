"""대응 안내(/respond) 평가: 작업성공률 · 오절차비율 · 필수절차 누락률.

사용법
  python eval/eval_respond.py                          # 지금 코드의 규칙 기반 respond 평가
  python eval/eval_respond.py --url http://127.0.0.1:8000   # 켜 둔 서버의 /respond 평가 (Response Agent 붙인 뒤)

지표
  작업성공률  = 필수 절차를 모두 안내하고, 오절차가 하나도 없고, 필요한 전화 버튼이 모두 있고,
               돈을 보냈으면(lost_money) 지급정지를 맨 먼저 안내한 케이스 비율
  오절차비율  = 안내한 절차 중 정답표의 필수·허용에 없는 절차의 비율
  누락률      = 정답표의 필수 절차 중 안내하지 않은 비율
"""
import argparse
import json
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent))


def call_local(state):
    import mock_logic
    from schemas import DamageState
    return mock_logic.respond(DamageState(**state)).model_dump()


def call_http(url):
    def f(state):
        req = urllib.request.Request(url.rstrip("/") + "/respond", data=json.dumps(state).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    return f


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url")
    ap.add_argument("--verbose", "-v", action="store_true")
    args = ap.parse_args()
    respond = call_http(args.url) if args.url else call_local
    cases = json.loads((HERE / "respond_cases.json").read_text(encoding="utf-8"))

    ok = out_steps = wrong_steps = req_total = req_missed = 0
    fails = []
    for c in cases:
        res = respond(c["state"])
        got = [s["id"] for s in res["steps"]]
        calls = [x["number"] for x in res["calls"]]
        ok_set = set(c["required"]) | set(c["allowed"])
        wrong = [g for g in got if g not in ok_set]
        missed = [r for r in c["required"] if r not in got]
        missed_calls = [n for n in c["required_calls"] if n not in calls]
        first_right = not c.get("first_step") or (got[:1] == [c["first_step"]])
        out_steps += len(got); wrong_steps += len(wrong)
        req_total += len(c["required"]); req_missed += len(missed)
        success = not wrong and not missed and not missed_calls and first_right
        ok += success
        if not success:
            fails.append((c["id"], {"오절차": wrong, "누락": missed, "전화누락": missed_calls,
                                    "첫절차": None if first_right else got[:1]}))
        if args.verbose:
            print(f'{c["id"]:<28} {"성공" if success else "실패"}  안내 {len(got)}개  오절차 {wrong}  누락 {missed}  전화누락 {missed_calls}')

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
