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


def shows(s, item):
    """Does the sentence show this grammar feature or contain this word?"""
    return item in s["feats"] or item in s["keys"]


def pick(unit, sentences, spare, cfg):
    """Candidates for one unit. `sentences` became usable in this unit; `spare` became usable
    earlier and was never proposed (used only for what the unit must practise)."""
    ideal = 3 + unit["unit"] // 16
    ranked = order(sentences, ideal)
    focus = unit["opens"] + [p for p in unit["practise"] if p not in unit["opens"]]
    chosen, ids, patterns, openings = [], set(), set(), collections.Counter()
    cover, own = collections.Counter(), {s["id"] for s in sentences}

    def take(s):
        start = " ".join(s["pat"].split()[:2])
        if s["id"] in ids or s["pat"] in patterns or openings[start] >= cfg["max_same_opening"]:
            return False
        s["targets"] = sorted(set(s["targets"] if s["id"] in own else []) | {f for f in focus if shows(s, f)})
        chosen.append(s); ids.add(s["id"]); patterns.add(s["pat"]); openings[start] += 1
        cover.update(s["targets"])
        return True

    full = lambda: len(chosen) >= cfg["candidates_per_unit"]
    for round_ in range(1, cfg["min_per_word"] + 1):           # 1. every new word: one sentence each, then a second each, ...
        for w in unit["words"]:
            if cover[w["key"]] < round_ and not full():
                next((s for s in ranked if w["key"] in s["keys"] and take(s)), None)
    share = -(-cfg["min_per_grammar"] // max(1, len(focus)))     # the grammar budget is shared between the unit's points
    for f in focus:                                           # 2. what the unit opens or practises
        for s in ranked + (order(spare, ideal) if cover[f] < share else []):
            if cover[f] >= share or full():
                break
            if shows(s, f):
                take(s)
    for s in ranked:                                          # 3. fill
        if full():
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
    total, spare = 0, []
    for u in plan["units"]:
        chosen = pick(u, by_unit[u["unit"]], spare, cfg)
        used = {s["id"] for s in chosen}
        spare = [s for s in spare if s["id"] not in used] + [s for s in by_unit[u["unit"]] if s["id"] not in used]
        total += common.write_jsonl(out / f"u{u['unit']:02d}.jsonl", (
            dict(id=s["id"], unit=u["unit"], sv=s["sv"], source=SOURCE[s["src"]], nw=s["nw"],
                 targets=s["targets"], keys=s["keys"], grammar=s["feats"]) for s in chosen))
    print(f"choose: {total} candidates in {len(plan['units'])} units")
