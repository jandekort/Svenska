"""Step 5: candidates + verdicts -> build/units/uNN.jsonl, docs/course.js, and the checks.

docs/course.js holds the outline and every finished unit in one file that docs/index.html
loads, so the course can be browsed and practised by opening that page in a browser.

A verdict is one line in verdicts/uNN.jsonl, written once by the judge:
    {"id": "lb:...", "verdict": "ok", "en": ["English.", "Alternative."]}
    {"id": "8s:...", "verdict": "reject", "reason": "needs context"}
Sentences never change, so a verdict is permanent. The human can overrule an "ok" by
adding a line with the sentence id to verdicts/human.jsonl (the course interface exports these). The unit keeps the first accepted
candidates, in candidate order, up to the target. Nothing is repaired: a rejected
sentence is simply not used.

Checks (errors make the command exit with status 1):
  the plan teaches no word twice; every unit sentence uses only words and grammar taught
  by its unit; every verdict is well formed; no Swedish sentence appears twice in the course.
Everything is written to build/reports/status.md.
"""
import collections, json, sys, tomllib
from . import common


def read_verdicts(errors, repeats=None):
    """Every verdict in verdicts/u*.jsonl, by sentence id. A verdict belongs to the sentence,
    not to the unit whose file holds it: when the plan changes, sentences keep their verdicts.
    If a sentence was judged twice, the first verdict counts (files in name order, lines in
    file order); `repeats` collects the later ones."""
    out = {}
    for path in sorted(common.VERDICTS.glob("u*.jsonl")):
        read_file(path, out, errors, repeats if repeats is not None else [])
    return out


def read_file(path, out, errors, repeats):
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        where = f"{path.name} line {n}"
        try:
            v = json.loads(line)
        except json.JSONDecodeError:
            errors.append(f"{where}: not valid JSON"); continue
        if not isinstance(v, dict) or not isinstance(v.get("id"), str) or v.get("verdict") not in ("ok", "reject"):
            errors.append(f"{where}: needs \"id\" and \"verdict\" (\"ok\" or \"reject\")"); continue
        if v["verdict"] == "ok" and not (isinstance(v.get("en"), list) and v["en"]
                                         and all(isinstance(e, str) and e.strip() for e in v["en"])):
            errors.append(f"{where}: an accepted sentence needs \"en\": a list of English translations"); continue
        if v["verdict"] == "reject" and not str(v.get("reason", "")).strip():
            errors.append(f"{where}: a rejected sentence needs a \"reason\""); continue
        if v["id"] in out:
            repeats.append((where, v["id"], v["verdict"] == out[v["id"]]["verdict"])); continue
        out[v["id"]] = v


def grammar_notes(units, errors):
    """config/grammar.toml -> {unit number: note}, checked. The file is optional."""
    path = common.CONFIG / "grammar.toml"
    if not path.exists():
        return {}
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8")).get("unit", {})
    except tomllib.TOMLDecodeError as e:
        errors.append(f"grammar.toml: {e}"); return {}
    out = {}
    for name, g in data.items():
        if not name.isdigit() or int(name) not in units:
            errors.append(f"grammar.toml: [unit.{name}] is not a unit of the outline"); continue
        tables = g.get("table", [])
        for t in tables:
            if not t.get("head") or any(len(r) != len(t["head"]) for r in t.get("rows", [])):
                errors.append(f"grammar.toml: [unit.{name}] has a table row that is not as long as its head")
        out[int(name)] = dict(note=g.get("note", ""), tables=[dict(head=t.get("head", []), rows=t.get("rows", [])) for t in tables],
                              words=g.get("words", []), examples=g.get("examples", []))
    return out


def examples(items, final, by_id, limit=3):
    """Up to `limit` short sentences of the unit: one per item (grammar feature or word) in
    turn, shortest first, no two with the same first two words. Without items: the shortest."""
    shows = lambda x, i: i in by_id[x["id"]]["grammar"] or i in by_id[x["id"]]["keys"]
    ranked = sorted(final, key=lambda x: (by_id[x["id"]]["nw"], x["id"]))
    chosen, starts = [], set()
    for round_ in range(limit):
        for i in (items or [None]):
            for x in ranked:
                start = " ".join(x["sv"].lower().split()[:2])
                if x not in chosen and start not in starts and (i is None or shows(x, i)):
                    chosen.append(x); starts.add(start); break
            if len(chosen) >= limit:
                return [dict(sv=x["sv"], en=x["en"][0]) for x in chosen]
    return [dict(sv=x["sv"], en=x["en"][0]) for x in chosen]


def todo(unit):
    """Print the candidates of a unit that nobody has judged yet, one JSON object per line."""
    verdicts = read_verdicts([])
    path = common.BUILD / "candidates" / f"u{unit:02d}.jsonl"
    left = [c for c in common.read_jsonl(path) if c["id"] not in verdicts] if path.exists() else []
    for c in left:
        print(json.dumps(dict(id=c["id"], sv=c["sv"], source=c["source"], grammar=c["grammar"]), ensure_ascii=False))
    print(f"todo: {len(left)} candidates of unit {unit} without a verdict", file=sys.stderr)
    return 0


def run():
    cfg = common.settings()["choose"]
    plan = json.load(open(common.PLAN, encoding="utf-8"))
    errors, warnings, rows = [], [], []
    intro = {}
    for u in plan["units"]:
        for w in u["words"]:
            if w["key"] in intro:
                errors.append(f"plan: '{w['key']}' is taught in unit {intro[w['key']]} and again in unit {u['unit']}")
            intro[w["key"]] = u["unit"]
    out = common.BUILD / "units"
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("u*.jsonl"):
        old.unlink()
    seen, course = {}, []
    forms = json.load(open(common.FORMS, encoding="utf-8")) if common.FORMS.exists() else {}
    parts = json.load(open(common.PARTS, encoding="utf-8")) if common.PARTS.exists() else {}
    by_hand = {}                                               # the human's rejections overrule the judge
    hand = common.VERDICTS / "human.jsonl"
    if hand.exists():
        for line in hand.read_text(encoding="utf-8").splitlines():
            if line.strip():
                try:
                    by_hand[json.loads(line)["id"]] = True
                except (json.JSONDecodeError, KeyError, TypeError):
                    errors.append(f"human.jsonl: cannot read line: {line[:60]}")
    repeats = []
    verdicts = read_verdicts(errors, repeats)
    notes = grammar_notes({u["unit"] for u in plan["units"]}, errors)
    if repeats:
        differ = [r for r in repeats if not r[2]]
        warnings.append(f"{len(repeats)} sentence(s) were judged twice; the first verdict counts"
                        + (f". {len(differ)} of the second verdicts disagree: " + ", ".join(f"{w} ({i})" for w, i, _ in differ[:10]) if differ else ""))
    for u in plan["units"]:
        n = u["unit"]
        cand_path = common.BUILD / "candidates" / f"u{n:02d}.jsonl"
        cands = list(common.read_jsonl(cand_path)) if cand_path.exists() else []
        accepted = [c for c in cands if verdicts.get(c["id"], {}).get("verdict") == "ok" and c["id"] not in by_hand]
        # Which accepted sentences to keep: first those a new word or a grammar point still
        # needs, in candidate order; then the rest up to the target, those on the chapter's
        # theme before the others, each in candidate order.
        focus = set(u["opens"]) | set(u.get("practise", []))
        share = -(-cfg["keep_per_grammar"] // max(1, len(focus)))    # shared between the unit's grammar points
        need, keep = collections.Counter(), set()
        for c in accepted:
            wanted = [t for t in c["targets"] if need[t] < (share if t in focus else cfg["keep_per_word"])]
            if wanted and len(keep) < cfg["sentences_per_unit"]:
                keep.add(c["id"]); need.update(c["targets"])
        for themed in (True, False):                 # fill up: sentences on the chapter's theme first
            for c in accepted:
                if len(keep) < cfg["sentences_per_unit"] and bool(c.get("theme")) == themed:
                    keep.add(c["id"])
        final, cover = [], collections.Counter()
        for c in accepted:
            v = verdicts[c["id"]]
            if c["id"] not in keep:
                continue
            unknown = [k for k in c["keys"] if intro.get(k, 999) > n]
            closed = [f for f in c["grammar"] if plan["gates"].get(f, 0) > n]
            if unknown or closed:
                errors.append(f"u{n:02d} {c['id']}: not allowed in this unit (words {unknown}, grammar {closed})"); continue
            k = c["sv"].lower()
            if k in seen:
                errors.append(f"u{n:02d} {c['id']}: same sentence as {seen[k]}"); continue
            seen[k] = f"u{n:02d} {c['id']}"
            final.append(dict(id=c["id"], unit=n, sv=c["sv"], en=v["en"], source=c["source"], targets=c["targets"]))
            cover.update(c["targets"])
        if final:
            common.write_jsonl(out / f"u{n:02d}.jsonl", final)
        by_id = {c["id"]: c for c in cands}
        topic = sum(1 for x in final if any(f in by_id[x["id"]]["grammar"] or f in by_id[x["id"]]["keys"] for f in focus))
        themed = sum(1 for x in final if by_id[x["id"]].get("theme"))
        note = notes.get(n)
        if note:
            # Examples named in grammar.toml come first; they must be accepted candidates of
            # this unit. Any that are missing are replaced by automatic ones.
            ok = {c["id"]: c for c in accepted}
            named = [dict(sv=ok[i]["sv"], en=verdicts[i]["en"][0]) for i in note["examples"] if i in ok]
            gone = [i for i in note["examples"] if i not in ok]
            if gone:
                warnings.append(f"grammar.toml: [unit.{n}] names {len(gone)} example(s) that are not accepted sentences of the unit: " + ", ".join(gone))
            auto = examples(u["opens"] + u.get("practise", []) + note["words"], final, by_id)
            auto = [e for e in auto if e["sv"] not in {x["sv"] for x in named}]
            note = dict(note=note["note"], tables=note["tables"], examples=(named + auto)[:3])
        course.append(dict(unit=n, chapter=u["chapter"], title=u["title"], focus=u["focus"], opens=u["opens"], grammar=note,
                           words=[dict(key=w["key"], level=w["level"], theme=w["theme"], forms=forms.get(w["key"], [])[:3], gender=w.get("gender", ""),
                                       parts=parts.get(w["key"], {}).get("parts", []))
                                  for w in u["words"]],
                           sentences=[dict(id=x["id"], sv=x["sv"], en=x["en"], source=x["source"], targets=x["targets"]) for x in final]))
        judged = [c for c in cands if c["id"] in verdicts]
        thin = [w["key"] for w in u["words"] if cover[w["key"]] < cfg["keep_per_word"]] if final else []
        rows.append((n, u["title"], len(u["words"]), u["sentences"], len(cands), len(judged),
                     sum(1 for c in judged if verdicts[c["id"]]["verdict"] == "reject" or c["id"] in by_hand), len(final), len(thin),
                     topic if focus else "", themed))
        if focus and judged and len(judged) == len(cands) and topic < cfg["keep_per_grammar"] // 2:
            warnings.append(f"u{n:02d}: its topic ({u['focus']}) shows in only {topic} of {len(final)} sentences")
        if len(cands) < cfg["candidates_per_unit"]:
            warnings.append(f"u{n:02d}: only {len(cands)} candidates (the pool has {u['sentences']} sentences for this unit)")
        if judged and len(judged) == len(cands) and len(final) < cfg["sentences_per_unit"]:
            warnings.append(f"u{n:02d}: fully judged, {len(final)} sentences accepted, target {cfg['sentences_per_unit']}")
    with open(common.SITE / "course.js", "w", encoding="utf-8") as f:       # the outline and finished units, for docs/index.html
        f.write("window.COURSE = " + json.dumps(dict(target=cfg["sentences_per_unit"], units=course), ensure_ascii=False) + ";\n")
    common.REPORTS.mkdir(parents=True, exist_ok=True)
    with open(common.REPORTS / "status.md", "w", encoding="utf-8") as f:
        done = sum(1 for r in rows if r[7] >= cfg["sentences_per_unit"])
        f.write("# Status\n\nGenerated by `python3 -m svenska finalize`. Do not edit.\n\n")
        f.write(f"**{len(errors)} errors, {len(warnings)} warnings.** Units complete: {done} of {len(rows)}. "
                f"Sentences in the course: {sum(r[7] for r in rows)}.\n\n"
                "In the table, *on topic* counts the sentences that show what the unit opens or practises "
                "(empty for a unit without either), and *on theme* those with a noun from the chapter's theme lists.\n\n## Errors\n\n")
        f.writelines(f"- {e}\n" for e in errors) if errors else f.write("None.\n")
        f.write("\n## Warnings\n\n")
        f.writelines(f"- {w}\n" for w in warnings) if warnings else f.write("None.\n")
        f.write("\n## Units\n\n| unit | chapter | words | pool | candidates | judged | rejected | final | words under minimum | on topic | on theme |\n"
                "|---|---|---|---|---|---|---|---|---|---|---|\n")
        for r in rows:
            f.write("| " + " | ".join(str(x) for x in r) + " |\n")
    print(f"finalize: {sum(r[7] for r in rows)} sentences in {sum(1 for r in rows if r[7])} units; "
          f"{len(errors)} errors, {len(warnings)} warnings -> build/reports/status.md")
    return 1 if errors else 0
