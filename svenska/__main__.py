"""python3 -m svenska <step> [<step> ...]

  verify     raw/ matches raw/SHA256SUMS (raw data is never edited)
  extract    raw corpora          -> build/cache/pool.jsonl.gz      (once; about 4 minutes)
  plan       pool + config        -> build/plan.json, reports/plan.md        (seconds)
  choose     pool + plan          -> build/candidates/uNN.jsonl              (seconds)
  finalize   candidates + verdicts-> build/units/uNN.jsonl, reports/status.md (seconds)

  todo NN    prints the candidates of unit NN that have no verdict yet

  all        verify extract plan choose finalize
  course     plan choose finalize      (after editing config/)
"""
import sys
from . import common


def verify():
    bad = 0
    for line in (common.RAW / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        digest, name = line.split()
        path = common.RAW / name
        if not path.exists():
            print(f"verify: MISSING raw/{name}"); bad += 1
        elif common.sha256(path) != digest:
            print(f"verify: CHANGED raw/{name}"); bad += 1
    print("verify: " + ("ok" if not bad else f"{bad} problem(s); see raw/README.md"))
    return 1 if bad else 0


def main(argv):
    from . import extract, plan, choose, finalize
    steps = {"verify": verify, "extract": extract.run, "plan": plan.run, "choose": choose.run, "finalize": finalize.run}
    groups = {"all": list(steps), "course": ["plan", "choose", "finalize"]}
    if argv[:1] == ["todo"] and len(argv) == 2 and argv[1].isdigit():
        return finalize.todo(int(argv[1]))
    todo = [s for a in argv for s in groups.get(a, [a])]
    if not todo or any(s not in steps for s in todo):
        print(__doc__); return 2
    code = 0
    for s in todo:
        code = max(code, steps[s]() or 0)
        if code and s == "verify":
            break
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
