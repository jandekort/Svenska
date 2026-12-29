"""Step 3: propose candidate sentences per unit -> build/candidates/uNN.jsonl.

A sentence belongs to the first unit in which all its words are known and all its grammar
is open. From each unit's sentences a fixed number of candidates is proposed, in a fixed
order: first enough to cover every new word, then enough to show newly opened grammar,
then the rest, alternating between the two corpora and preferring a length that grows
slowly through the course. Near-duplicates and repeated openings are skipped.
The order matters: the final unit keeps the first accepted candidates.
"""
import collections, json
from . import common

SOURCE = {"lb": "LäSBarT", "8s": "8 Sidor"}


def assign(plan):
    """Sentences per unit, by the rule above. Returns {unit: [sentence, ...]} with 'targets' added."""
    intro = {w["key"]: u["unit"] for u in plan["units"] for w in u["words"]}
    gates = plan["gates"]
    by_unit = collections.defaultdict(list)
    for s in common.read_jsonl(common.POOL):
        if all(k in intro for k in s["keys"]):
            n = max([intro[k] for k in s["keys"]] + [common.gate_of(s["feats"], gates)])
            s["targets"] = sorted([k for k in s["keys"] if intro[k] == n] + [f for f in s["feats"] if gates.get(f) == n])
            by_unit[n].append(s)
    return by_unit


def order(sentences, ideal):
    """Deterministic preference order: corpora alternate, lengths near `ideal` first."""
    lists = {src: sorted((s for s in sentences if s["src"] == src), key=lambda s: (abs(s["nw"] - ideal), s["id"]))
             for src in SOURCE}
    merged = [(i, n, s) for n, src in enumerate(SOURCE) for i, s in enumerate(lists[src])]
    return [s for _, _, s in sorted(merged, key=lambda x: (x[0], x[1]))]


def pick(unit, sentences, cfg):
    ranked = order(sentences, ideal=3 + unit["unit"] // 16)
    chosen, ids, patterns, openings = [], set(), set(), collections.Counter()
    cover = collections.Counter()

    def take(s):
        start = " ".join(s["pat"].split()[:2])
        if s["id"] in ids or s["pat"] in patterns or openings[start] >= cfg["max_same_opening"]:
            return False
        chosen.append(s); ids.add(s["id"]); patterns.add(s["pat"]); openings[start] += 1
        cover.update(s["targets"])
        return True

    for w in unit["words"]:                                   # 1. every new word
        for s in ranked:
            if cover[w["key"]] >= cfg["min_per_word"] or len(chosen) >= cfg["candidates_per_unit"]:
                break
            if w["key"] in s["keys"]:
                take(s)
    for f in unit["opens"]:                                   # 2. newly opened grammar
        for s in ranked:
            if cover[f] >= cfg["min_per_grammar"] or len(chosen) >= cfg["candidates_per_unit"]:
                break
            if f in s["feats"]:
                take(s)
    for s in ranked:                                          # 3. fill
        if len(chosen) >= cfg["candidates_per_unit"]:
            break
        take(s)
    return chosen


def run():
    cfg = common.settings()["choose"]
    plan = json.load(open(common.PLAN, encoding="utf-8"))
    by_unit = assign(plan)
    out = common.BUILD / "candidates"
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("u*.jsonl"):
        old.unlink()
    total = 0
    for u in plan["units"]:
        chosen = pick(u, by_unit[u["unit"]], cfg)
        total += common.write_jsonl(out / f"u{u['unit']:02d}.jsonl", (
            dict(id=s["id"], unit=u["unit"], sv=s["sv"], source=SOURCE[s["src"]], nw=s["nw"],
                 targets=s["targets"], keys=s["keys"], grammar=s["feats"]) for s in chosen))
    print(f"choose: {total} candidates in {len(plan['units'])} units")
