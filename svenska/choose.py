"""Step 3: propose candidate sentences per unit -> build/candidates/uNN.jsonl.

A sentence belongs to the first unit in which all its words are known and all its grammar
is open. From each unit's sentences a fixed number of candidates is proposed, in a fixed
order: first enough to cover every new word, then enough to show what the unit opens or
practises, then enough on the chapter's theme, then the rest. Within each of these,
sentences on the chapter's theme come first, then those whose length is nearest to a
length that grows slowly through the course; the corpora alternate. Near-duplicates and
repeated openings are skipped.
"""
import collections, json
from . import common

SOURCE = common.SOURCE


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


def on_theme(s, theme):
    """Is the sentence about the chapter's themes: does it contain a noun from their lists?
    Only nouns count. The lists also hold very common verbs and function words (gå, komma,
    till), and a lemma such as skola is both "school" and the auxiliary ska."""
    return any(k.endswith("/nn") and k[:-3] in theme for k in s["keys"])


def order(sentences, ideal, theme=()):
    """Deterministic preference order: sentences on the chapter's theme first (when `theme`
    is given), then lengths near `ideal`; corpora alternate."""
    lists = {src: sorted((s for s in sentences if s["src"] == src),
                         key=lambda s: (bool(theme) and not on_theme(s, theme), abs(s["nw"] - ideal), s["id"]))
             for src in SOURCE}
    merged = [(i, n, s) for n, src in enumerate(SOURCE) for i, s in enumerate(lists[src])]
    return [s for _, _, s in sorted(merged, key=lambda x: (x[0], x[1]))]


def shows(s, item):
    """Does the sentence show this grammar feature or contain this word?"""
    return item in s["feats"] or item in s["keys"]


def pick(unit, sentences, spare, cfg, theme=frozenset()):
    """Candidates for one unit. `sentences` became usable in this unit; `spare` became usable
    earlier and was never proposed (used for what the unit must practise and for the theme
    fill). `theme`: the words of the chapter's themes."""
    ideal = 3 + unit["unit"] // 16
    first = theme if cfg.get("theme_first") else ()
    ranked = order(sentences, ideal, first)
    spare_ranked = []

    def spares():                                             # ranked once, and only when needed
        if not spare_ranked:
            spare_ranked.extend(order(spare, ideal, first))
        return spare_ranked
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
        for s in ranked + (spares() if cover[f] < share else []):
            if cover[f] >= share or full():
                break
            if shows(s, f):
                take(s)
    want = cfg.get("min_theme", 0) if theme else 0            # 3. theme fill: sentences on the chapter's theme
    have = sum(1 for s in chosen if on_theme(s, theme))
    for s in (ranked + spares()) if have < want else []:
        if have >= want or full():
            break
        if on_theme(s, theme) and take(s):
            have += 1
    for s in ranked:                                          # 4. fill
        if full():
            break
        take(s)
    return chosen


def run():
    cfg = common.settings()["choose"]
    plan = json.load(open(common.PLAN, encoding="utf-8"))
    themes = common.themes()
    by_unit = assign(plan)
    out = common.BUILD / "candidates"
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("u*.jsonl"):
        old.unlink()
    total, spare = 0, []
    for u in plan["units"]:
        theme = frozenset(w for t in u["themes"] for w in themes[t])
        chosen = pick(u, by_unit[u["unit"]], spare, cfg, theme)
        for s in chosen:
            s["theme"] = on_theme(s, theme)
        used = {s["id"] for s in chosen}
        spare = [s for s in spare if s["id"] not in used] + [s for s in by_unit[u["unit"]] if s["id"] not in used]
        total += common.write_jsonl(out / f"u{u['unit']:02d}.jsonl", (
            dict(id=s["id"], unit=u["unit"], sv=s["sv"], source=SOURCE[s["src"]], nw=s["nw"],
                 targets=s["targets"], keys=s["keys"], grammar=s["feats"], theme=s["theme"]) for s in chosen))
    print(f"choose: {total} candidates in {len(plan['units'])} units")
