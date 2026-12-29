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
import collections, json
from . import common


def read_verdicts(unit, errors):
    path, out = common.VERDICTS / f"u{unit:02d}.jsonl", {}
    if not path.exists():
        return out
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
            errors.append(f"{where}: second verdict for {v['id']}"); continue
        out[v["id"]] = v
    return out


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
    by_hand = {}                                               # the human's rejections overrule the judge
    hand = common.VERDICTS / "human.jsonl"
    if hand.exists():
        for line in hand.read_text(encoding="utf-8").splitlines():
            if line.strip():
                try:
                    by_hand[json.loads(line)["id"]] = True
                except (json.JSONDecodeError, KeyError, TypeError):
                    errors.append(f"human.jsonl: cannot read line: {line[:60]}")
    for u in plan["units"]:
        n = u["unit"]
        cand_path = common.BUILD / "candidates" / f"u{n:02d}.jsonl"
        cands = list(common.read_jsonl(cand_path)) if cand_path.exists() else []
        verdicts = read_verdicts(n, errors)
        stale = set(verdicts) - {c["id"] for c in cands}
        if stale:
            warnings.append(f"u{n:02d}: {len(stale)} verdict(s) for sentences that are no longer candidates (kept, unused)")
        final, cover = [], collections.Counter()
        for c in cands:
            v = verdicts.get(c["id"])
            if not v or v["verdict"] != "ok" or c["id"] in by_hand or len(final) >= cfg["sentences_per_unit"]:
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
        course.append(dict(unit=n, chapter=u["chapter"], title=u["title"], focus=u["focus"], opens=u["opens"],
                           words=[dict(key=w["key"], level=w["level"], theme=w["theme"], forms=forms.get(w["key"], [])[:3])
                                  for w in u["words"]],
                           sentences=[dict(id=x["id"], sv=x["sv"], en=x["en"], source=x["source"], targets=x["targets"]) for x in final]))
        judged = [c for c in cands if c["id"] in verdicts]
        thin = [w["key"] for w in u["words"] if cover[w["key"]] < cfg["min_per_word"]] if final else []
        rows.append((n, u["title"], len(u["words"]), u["sentences"], len(cands), len(judged),
                     sum(1 for c in judged if verdicts[c["id"]]["verdict"] == "reject" or c["id"] in by_hand), len(final), len(thin)))
        if len(cands) < cfg["candidates_per_unit"]:
            warnings.append(f"u{n:02d}: only {len(cands)} candidates (the pool has {u['sentences']} sentences for this unit)")
        if judged and len(judged) == len(cands) and len(final) < cfg["sentences_per_unit"]:
            warnings.append(f"u{n:02d}: fully judged, {len(final)} sentences accepted, target {cfg['sentences_per_unit']}")
    with open(common.SITE / "course.js", "w", encoding="utf-8") as f:       # the outline and finished units, for docs/index.html
        f.write("window.COURSE = " + json.dumps(dict(target=cfg["sentences_per_unit"], units=course), ensure_ascii=False) + ";\n")
    common.REPORTS.mkdir(parents=True, exist_ok=True)
    with open(common.REPORTS / "status.md", "w", encoding="utf-8") as f:
        done = sum(1 for r in rows if r[7] >= cfg["sentences_per_unit"])
        f.write("# Status\n\nGenerated by `python -m svenska finalize`. Do not edit.\n\n")
        f.write(f"**{len(errors)} errors, {len(warnings)} warnings.** Units complete: {done} of {len(rows)}. "
                f"Sentences in the course: {sum(r[7] for r in rows)}.\n\n## Errors\n\n")
        f.writelines(f"- {e}\n" for e in errors) if errors else f.write("None.\n")
        f.write("\n## Warnings\n\n")
        f.writelines(f"- {w}\n" for w in warnings) if warnings else f.write("None.\n")
        f.write("\n## Units\n\n| unit | chapter | words | pool | candidates | judged | rejected | final | words under minimum |\n"
                "|---|---|---|---|---|---|---|---|---|\n")
        for r in rows:
            f.write("| " + " | ".join(str(x) for x in r) + " |\n")
    print(f"finalize: {sum(r[7] for r in rows)} sentences in {sum(1 for r in rows if r[7])} units; "
          f"{len(errors)} errors, {len(warnings)} warnings -> build/reports/status.md")
    return 1 if errors else 0
