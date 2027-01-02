"""Step 2: choose the vocabulary of every unit -> build/plan.json, build/reports/plan.md.

Deterministic. For each unit in turn, words are picked one at a time; each pick is the
candidate with the highest

    score = (sentences it makes usable now
             + a little credit for sentences that would then be one word short
             + a little credit for how common the word is)
            x level weight   (A1 words are preferred to A2, A2 to B1)
            x theme weight   (on a theme list of this chapter: bonus;
                              only on a theme list of a later chapter: held back for it)

A word is a candidate only if it has a level A1, A2 or B1 (Sen*Lex, with the Kelly list
as fallback) and the pool has enough sentences containing it. A level is not planned before the unit at
which it opens. Grammar is respected throughout: a sentence only counts for a unit once
every grammar feature in it has been opened (config/outline.toml). Sentences are weighted
by source so that the larger corpus does not decide the vocabulary alone.
"""
import collections, csv, json, re
from . import common

LEVELS = ("A1", "A2", "B1")


def word_levels(min_count, extra=None):
    """Vocabulary key -> level A1, A2 or B1.

    1. Sen*Lex: the first level at which coursebooks use the word at least min_count times.
    2. Kelly list, for words Sen*Lex does not list separately (it lacks some of the commonest
       words, such as börja, köpa, efter): Kelly's levels 1-3, which are frequency bands.
    3. A few words named in the settings ([extra_levels]).
    """
    counts = collections.defaultdict(collections.Counter)
    with open(common.SENLEX, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            cls = r["Lemgram"].partition("..")[2].split(".")[0]
            if len(cls) == 2 and cls != "pm":            # single words only, no names
                counts[common.key(r["Lemgram"])][r["CEFR"]] += int(r["Receptive"] or 0)
    out = {}
    for k, c in counts.items():
        for lv in LEVELS:
            if c[lv] >= min_count:
                out[k] = lv
                break
    senlex = set(counts)
    feat = lambda entry, name: (re.search(rf'att="{name}" val="([^"]*)"', entry) or [None, ""])[1]
    for entry in re.findall(r"<LexicalEntry>(.*?)</LexicalEntry>", common.KELLY.read_text(encoding="utf-8"), re.S):
        k, n = common.key(f"{feat(entry, 'writtenForm')}..{feat(entry, 'partOfSpeech')}.1"), int(feat(entry, "cefr"))
        if k not in senlex and n <= 3 and n < LEVELS.index(out.get(k, "B1")) + 2:
            out[k] = LEVELS[n - 1]
    out.update(extra or {})
    return out


# Coursebooks also list the letters of the alphabet as words. A one-letter word is taught
# only if it is named here: the preposition i and ö (island). Not å: in the corpora it is
# mostly the exclamation, or a colloquial spelling of att and och.
ONE_LETTER_WORDS = {"i", "ö"}


def noun_genders():
    """Noun key -> "en", "ett" or "en/ett". From Sen*Lex, which gives each noun its gender;
    for nouns it does not list, from the Kelly list. A noun that occurs only in the plural
    has none. A noun neither list covers takes the gender the corpora tag it with."""
    votes = collections.defaultdict(collections.Counter)
    with open(common.SENLEX, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if "..nn." in r["Lemgram"]:
                g = r["Gender"]
                g = "en/ett" if g.startswith("Common or") else "en" if g.startswith("Common") else "ett" if g.startswith("Neuter") else ""
                if g:
                    votes[common.key(r["Lemgram"])][g] += int(r["Receptive"] or 0) + 1
    out = {k: ("en/ett" if c["en"] and c["ett"] and min(c["en"], c["ett"]) * 4 >= max(c["en"], c["ett"]) else c.most_common(1)[0][0])
           for k, c in votes.items()}
    feat = lambda entry, name: (re.search(rf'att="{name}" val="([^"]*)"', entry) or [None, ""])[1]
    for entry in re.findall(r"<LexicalEntry>(.*?)</LexicalEntry>", common.KELLY.read_text(encoding="utf-8"), re.S):
        if feat(entry, "partOfSpeech") == "nn" and feat(entry, "gram") in ("en", "ett", "en/ett"):
            out.setdefault(common.key(f"{feat(entry, 'writtenForm')}..nn.1"), feat(entry, "gram"))
    for k, p in json.load(open(common.PARTS, encoding="utf-8")).items():
        if p["gender"]:
            out.setdefault(k, p["gender"])
    return out


def excluded():
    lines = (common.CONFIG / "exclude.txt").read_text(encoding="utf-8").splitlines()
    return {x.strip() for x in lines if x.strip() and not x.startswith("#")}


def lemma_of(k):
    return k.rsplit("/", 1)[0]


def run():
    cfg = common.settings()
    P, L = cfg["plan"], cfg["levels"]
    units, gates = common.outline()
    level, skip, theme_words = word_levels(L["min_count"], cfg["extra_levels"]), excluded(), common.themes()
    gender = noun_genders()
    for u in units:
        for t in u["themes"]:
            if t not in theme_words:
                raise SystemExit(f"outline.toml: chapter '{u['title']}' names theme '{t}', missing from themes.toml")

    pool = list(common.read_jsonl(common.POOL))
    count = collections.Counter(k for s in pool for k in s["keys"])
    for k in count:                                            # Sen*Lex files finns under finna:
        base = lemma_of(k).removesuffix("s") + "/vb"           # an s-verb takes the level of its base
        if k.endswith("s/vb") and k not in level and base in level:
            level[k] = level[base]
    universe = {k for k, lv in level.items()
                if count[k] >= P["min_support"] and lemma_of(k) not in skip and (len(lemma_of(k)) > 1 or lemma_of(k) in ONE_LETTER_WORDS)}

    # Only sentences made entirely of candidate words can ever be used.
    keys, gate, weight, index = [], [], [], collections.defaultdict(list)
    for s in pool:
        if all(k in universe for k in s["keys"]):
            for k in s["keys"]:
                index[k].append(len(keys))
            keys.append(s["keys"]); gate.append(common.gate_of(s["feats"], gates))
            weight.append(P["source_weight"][s["src"]])
    missing = [len(k) for k in keys]
    by_gate = collections.defaultdict(list)
    for i, g in enumerate(gate):
        by_gate[g].append(i)
    support = collections.Counter()
    for k, idx in index.items():
        support[k] = sum(weight[i] for i in idx)

    known, intro, unknown_practise = set(), {}, []
    sole, two = collections.Counter(), collections.Counter()   # weighted sentences 1 / 2 words short
    usable = collections.Counter()                             # sentences per unit (plain count)
    plan = []

    def rest(i):
        return [k for k in keys[i] if k not in known]

    for u in units:
        n = u["unit"]
        for i in by_gate[n]:                                   # grammar opens: these sentences now count
            if missing[i] == 0: usable[n] += 1
            elif missing[i] == 1: sole[rest(i)[0]] += weight[i]
            elif missing[i] == 2:
                for k in rest(i): two[k] += weight[i]
        here = {w for t in u["themes"] for w in theme_words[t]}
        later = {w for v in units if v["chapter"] > u["chapter"] for t in v["themes"] for w in theme_words[t]} - here
        words, themed = [], 0
        due = [k for k in u["practise"] if "/" in k and k not in known]      # a practised word is taught here at the latest
        for k in due:
            if k not in universe:
                unknown_practise.append(f"unit {n}: {k}")
        due = [k for k in due if k in universe]
        for _ in range(P["words_per_unit"]):
            best, best_score = (due.pop(0), None) if due else (None, None)
            for k in (universe - known if best is None else ()):
                if n < L["opens"][level[k]]:
                    continue                                   # this level is not taught yet
                lemma = lemma_of(k)
                t = (P["theme_bonus"] if lemma in here and themed < P["max_theme_words"]
                     else P["later_theme_weight"] if lemma in later else 1.0)
                score = ((sole[k] + 0.25 * two[k] + P["frequency_weight"] * support[k]) * L["weight"][level[k]] * t, k)
                if best is None or score > best_score:
                    best, best_score = k, score
            if best is None:
                break
            k = best
            gained = 0
            known.add(k); intro[k] = n
            for i in index[k]:
                missing[i] -= 1
                if gate[i] > n:
                    continue                                   # counted when its grammar opens
                if missing[i] == 0:
                    sole[k] -= weight[i]; usable[n] += 1; gained += 1
                elif missing[i] == 1:
                    other = rest(i)[0]
                    two[k] -= weight[i]; two[other] -= weight[i]; sole[other] += weight[i]
                elif missing[i] == 2:
                    for o in rest(i): two[o] += weight[i]
            themed += lemma_of(k) in here
            words.append(dict(key=k, level=level[k], theme=lemma_of(k) in here, unlocks=gained, gender=gender.get(k, "")))
        plan.append(dict(u, words=words, sentences=usable[n]))

    common.BUILD.mkdir(exist_ok=True)
    json.dump(dict(gates=gates, units=plan), open(common.PLAN, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    report(plan, universe, level, intro, len(keys), len(pool))
    for x in unknown_practise:
        print(f"plan: warning: practise word without a level or with too few sentences, {x}")
    print(f"plan: {len(intro)} words in {len(plan)} units; {sum(usable.values())} of {len(pool)} pool sentences usable")


def report(plan, universe, level, intro, n_candidate_sentences, n_pool):
    forms = json.load(open(common.FORMS, encoding="utf-8"))

    def show(w):
        lemma, seen = lemma_of(w["key"]), forms.get(w["key"], [])
        return (lemma + (f" [{seen[0]}]" if seen and lemma not in seen else "") + ("*" if w["theme"] else "")
                + ("" if w["level"] == "A1" else f" ({w['level']})"))

    common.REPORTS.mkdir(parents=True, exist_ok=True)
    with open(common.REPORTS / "plan.md", "w", encoding="utf-8") as f:
        f.write("# Planned vocabulary\n\nGenerated by `python3 -m svenska plan`. Do not edit; change `config/` instead.\n\n")
        f.write(f"Candidate words: {len(universe)} ("
                + ", ".join(f"{lv} {sum(1 for k in universe if level[k] == lv)}" for lv in LEVELS) + "). ")
        f.write("Planned: " + ", ".join(f"{lv} {sum(1 for k in intro if level[k] == lv)}" for lv in LEVELS) + ".\n\n")
        f.write(f"Pool sentences: {n_pool}; made only of candidate words: {n_candidate_sentences}; "
                f"usable in the course: {sum(u['sentences'] for u in plan)}.\n\n")
        f.write("| unit | chapter | focus | opens | words | on theme | sentences |\n|---|---|---|---|---|---|---|\n")
        for u in plan:
            f.write(f"| {u['unit']} | {u['chapter']} {u['title']} | {u['focus']} | {' '.join(u['opens'])} | "
                    f"{len(u['words'])} | {sum(w['theme'] for w in u['words'])} | {u['sentences']} |\n")
        f.write("\n## Words per unit\n\nIn the order they were picked. A star marks a word from the chapter's theme lists. "
                "A2 and B1 are marked; A1 is not. Square brackets give the usual written form where the "
                "dictionary form itself does not occur.\n")
        for u in plan:
            f.write(f"\n**Unit {u['unit']}** ({u['title']}: {u['focus']})  \n" + ", ".join(show(w) for w in u["words"]) + "\n")
    with open(common.BUILD / "vocabulary.tsv", "w", encoding="utf-8") as f:
        f.write("unit\tchapter\tkey\tlevel\ton_theme\tsentences_unlocked\tcommon_forms\n")
        for u in plan:
            for w in u["words"]:
                f.write(f"{u['unit']}\t{u['chapter']}\t{w['key']}\t{w['level']}\t{int(w['theme'])}\t{w['unlocks']}\t"
                        f"{' '.join(forms.get(w['key'], []))}\n")
