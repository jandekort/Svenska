"""Step 1: raw corpora -> build/cache/pool.jsonl.gz  (runs once; a few minutes).

The corpora come from Språkbanken already analysed: every token carries its part of
speech, its inflection ("msd", SUC tagset) and its SALDO lemgram. This step only reads
those annotations; it runs no tagger of its own.

Per sentence it keeps: id, source, text, word count, vocabulary keys, grammar features and
a pattern (the words with names replaced, used to avoid near-duplicates).
It also records the most common written forms of every word (build/cache/forms.json).
Sentences that cannot stand alone are dropped; build/reports/extract.md says how many and why.
"""
import bz2, collections, csv, json, re, unicodedata
from . import common

TOKEN = re.compile(r"^\s*<(?:w|token)\s(.*?)>([^<]*)</(?:w|token)>")
SENT_ID = re.compile(r'<sentence[^>]*\sid="([^"]+)"')
ATTR = {a: re.compile(r'\b' + a + r'="([^"]*)"') for a in ("pos", "msd", "lex", "_tail", "complemgram")}
PUNCT = ("MAD", "MID", "PAD")
PERSONAL = {"jag", "du", "han", "hon", "vi", "ni", "de", "den"}
# The corpora give no dictionary entry to some of the commonest words (the relative pronoun
# som, många, varje, vilken). A word of one of these classes without an entry is kept under
# its own written form; nouns, verbs and participles without an entry still drop the sentence.
NO_ENTRY_OK = {"HP", "HD", "HA", "HS", "DT", "PN", "PS", "SN", "KN", "PP", "PL", "IE", "IN", "AB", "JJ", "RO"}
SENTENCE_ADVERBS = {"inte", "aldrig", "alltid", "ofta", "bara", "också", "kanske", "gärna", "redan", "sällan", "ännu", "nog"}
CLAUSE_OPENERS = {"SN", "HP", "HA", "HD"}
ENTITIES = (("&amp;", "&"), ("&lt;", "<"), ("&gt;", ">"), ("&quot;", '"'), ("&apos;", "'"))


def verb_classes():
    """Conjugation class per verb lemma, from Sen*Lex: 1, 2, 3, or 4 (strong and irregular)."""
    votes = collections.defaultdict(collections.Counter)
    with open(common.SENLEX, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            c = r["Conjugation"]
            cls = 4 if c.startswith(("4", "Irregular")) else int(c[0]) if c[:1] in "123" else 0
            if cls and ".." in r["Lemgram"]:
                votes[r["Lemgram"].split("..")[0]][cls] += 1 + int(r["Receptive"] or 0)
    classes = {lemma: v.most_common(1)[0][0] for lemma, v in votes.items()}
    classes.update(common.settings()["verb_class_override"])
    return classes


def is_compound(lex, splits):
    """The corpus proposes a split for almost every word (skolan as sko+lan). A word counts
    as a compound when its dictionary form has at least eight letters and ends with the last
    part of the most probable split, and all parts are nouns, verbs or adjectives of at
    least four letters: arbetskamrat = arbete + kamrat. Roughly one in six is still not a
    compound (undervisning)."""
    lemma = lex.strip("|").split("|")[0].split("..")[0]
    parts = [x.split("..") for x in splits.strip("|").split("|")[0].split(":")[0].split("+")]
    return (len(parts) >= 2 and len(lemma) >= 8 and lemma.endswith(parts[-1][0])
            and all(len(x) == 2 and len(x[0]) >= 4 and x[1][:2] in ("nn", "vb", "av") for x in parts))


def slot(pos, msd, key):
    """Which principal part of its word a token is, or None. The order of the names is the
    order in which a word list shows them: stanna - stannar, stannade, stannat; bil - bilen,
    bilar; hård - hårt, hårda. A verb that only exists with -s (finnas) shows its s-forms."""
    m, (lemma, _, cls) = msd.split("."), key.rpartition("/")
    if pos == "VB" and cls == "vb" and len(m) == 3 and m[2] == ("SFO" if lemma.endswith("s") else "AKT"):
        return {"PRS": "1 present", "PRT": "2 past", "SUP": "3 supine"}.get(m[1])
    if pos == "NN" and cls == "nn" and len(m) == 5 and m[4] == "NOM":
        return {("SIN", "DEF"): "1 definite", ("PLU", "IND"): "2 plural"}.get((m[2], m[3]))
    if pos == "JJ" and cls == "av" and len(m) == 6 and m[1] == "POS" and m[2] != "MAS":
        if m[2:5] == ["NEU", "SIN", "IND"]:
            return "1 neuter"
        if "PLU" in m[3] or (m[3], m[4]) == ("SIN", "DEF"):
            return "2 plural"
    return None


def finite(tok):
    return tok[1] == "VB" and any(x in tok[2] for x in ("PRS", "PRT"))


def features(tokens, vclass, extra=None):
    """Grammar features of a sentence; names match the `opens` and `practise` lists in
    config/outline.toml.  tokens: (text, pos, msd, lemma);  extra: per token
    (is a compound, lemgrams) or None."""
    f = set()
    low = [t[0].lower() for t in tokens]
    for i, (text, pos, msd, lemma) in enumerate(tokens):          # features that are practised, not gated
        nxt = tokens[i + 1] if i + 1 < len(tokens) else ("", "", "", "")
        if pos == "PN" and low[i] in ("den", "det", "de", "dem"):
            f.add("pron3")
        if pos == "AB" and low[i] in SENTENCE_ADVERBS and i > 0:
            if finite(nxt) and any(t[1] in CLAUSE_OPENERS for t in tokens[:i]):
                f.add("subadv")                                    # ... att han inte kommer
            elif finite(tokens[i - 1]) or (i > 1 and finite(tokens[i - 2]) and tokens[i - 1][1] in ("PN", "NN", "PM")):
                f.add("advpos")                                    # han kommer inte / kommer han inte
        if pos == "DT" and low[i] in ("den", "det", "de") and nxt[1] == "JJ" and i + 2 < len(tokens) \
                and tokens[i + 2][1] == "NN" and "DEF" in tokens[i + 2][2].split("."):
            f.add("detadj")
        if pos == "AB" and ("KOM" in msd.split(".") or "SUV" in msd.split(".")):
            f.add("advcmp")
        if pos == "JJ" and nxt[1] == "NN":
            f.add("attr")
        if pos == "HA" and low[i] in ("där", "dit"):
            f.add("reladv")
        if extra:
            compound, lemgrams = extra[i]
            if compound and pos == "NN": f.add("compound")
            for g in lemgrams:
                if "_" in g.split("..")[0]:
                    f.add("partverb" if "..vbm." in g else "idiom")
    for i, (text, pos, msd, lemma) in enumerate(tokens):
        m = msd.split(".")
        if pos == "NN":
            if "SIN" in m and "DEF" in m: f.add("def")
            if "PLU" in m: f.add("defplur" if "DEF" in m else "plur")
            if "GEN" in m: f.add("gen")
        elif pos == "PM":
            if "GEN" in m: f.add("gen")
        elif pos == "JJ":
            if "DEF" in m and "SIN" in m: f.add("adjdef")
        elif pos in ("PS", "HS"):
            f.add("poss")
        elif pos == "PN":
            if low[i] == "sig": f.add("refl")
            elif msd.endswith(".OBJ") and lemma in PERSONAL: f.add("objpron")
        elif pos == "HP" and low[i] == "som":
            f.add("rel")
        elif pos == "RO":
            f.add("ord")
        elif pos == "VB":
            if "PRT" in m or "SUP" in m:                # hoppas conjugates like hoppa; unknown verbs wait
                f.add(f"v{vclass.get(lemma) or vclass.get(lemma.removesuffix('s'), 4)}")
            if "INF" in m: f.add("inf")
            if "IMP" in m: f.add("imp")
            if "KON" in m or low[i] == "skulle": f.add("cond")
            if "SFO" in m and not lemma.endswith("s"): f.add("pass")
        elif pos == "PC":
            f.add("pcprs" if "PRS" in m else "pcprf")
        if pos in ("JJ", "AB") and ("KOM" in m or "SUV" in m):
            f.add("cmp")
        if lemma == "denna" or (low[i] in ("den", "det", "de") and low[i + 1:i + 2] in (["här"], ["där"])):
            f.add("demo")
    return sorted(f)


def has_finite_verb(tokens):
    return any(t[1] == "VB" and any(x in t[2] for x in ("PRS", "PRT", "IMP")) for t in tokens)


def reject_reason(text, tokens, cfg, reporting, need_verb=True):
    """Why a sentence cannot stand alone as an exercise, or None if it can."""
    words = [t for t in tokens if t[1] not in PUNCT]
    if not cfg["min_words"] <= len(words) <= cfg["max_words"]:
        return "length"
    if not text[:1].isupper():
        return "does not start with a capital letter"
    if tokens[-1][1] != "MAD" or tokens[-1][0] not in ".!?":
        return "no final punctuation"
    if any(t[1] in ("MID", "PAD") and t[0] != "," for t in tokens) or any(c in text for c in "\"”“’'«»()–—:;/"):
        return "quotation, aside or list"
    if any(c.isdigit() for c in text):
        return "contains digits"
    if need_verb and not has_finite_verb(tokens):
        return "no finite verb"
    if words[0][0] in cfg["continuation_starts"]:
        return "continues a previous sentence"
    if reporting.search(text):
        return "reporting clause"
    if sum(1 for t in words if t[1] == "PM" or t[0].isupper() and len(t[0]) > 1) > cfg["max_names"]:
        return "too many names"
    return None


def sentences(path):
    """Yield (sentence id, [(text, pos, msd, lex, tail)]) from a Språkbanken corpus file."""
    sid, toks = None, []
    with bz2.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            if "<sentence" in line:
                m = SENT_ID.search(line)
                sid, toks = (m.group(1) if m else None), []
            elif "</sentence" in line:
                if sid and toks:
                    yield sid, toks
                sid, toks = None, []
            elif sid is not None:
                m = TOKEN.match(line)
                if m:
                    a, text = m.groups()
                    for old, new in ENTITIES:
                        text = text.replace(old, new)
                    g = {k: (r.search(a).group(1) if r.search(a) else None) for k, r in ATTR.items()}
                    toks.append((text, g["pos"] or "", g["msd"] or "", g["lex"] or "", g["_tail"],
                                 is_compound(g["lex"] or "", g["complemgram"] or "")))


def rebuild_text(toks):
    if any(t[4] is not None for t in toks):       # corpus records the spacing after each token
        s = "".join(t[0] + (t[4] or "").replace("\\s", " ").replace("\\n", " ").replace("\\t", " ") for t in toks)
    else:
        s = re.sub(r"\s+([.,!?])", r"\1", " ".join(t[0] for t in toks))
    return unicodedata.normalize("NFC", re.sub(r"\s+", " ", s).strip())


def run():
    cfg = common.settings()["sentences"]
    verbs = "|".join(cfg["reporting_verbs"])
    reporting = re.compile(rf"(,\s*(?:{verbs})\b)|(\b(?:{verbs})\s+(?:[A-ZÅÄÖ][\w-]*\s*)+[.!?]$)|(^Det (?:{verbs}|visar)\b)")
    vclass = verb_classes()
    stats = {src: collections.Counter() for src in common.CORPORA}
    examples = collections.defaultdict(list)
    seen = set()
    forms = collections.defaultdict(collections.Counter)      # surface forms seen per vocabulary key
    parts = collections.defaultdict(lambda: collections.defaultdict(collections.Counter))   # key -> principal part -> forms
    gender = collections.defaultdict(collections.Counter)     # noun key -> UTR / NEU, from singular forms

    # A sentence without a finite verb is normally a fragment. It is kept when the same words
    # occur as a whole sentence often enough, in enough corpora: then it is a fixed phrase
    # (Hej då. Tack så mycket! God morgon.). Such sentences are held until all corpora are read.
    said = collections.defaultdict(collections.Counter)      # words of a verbless sentence -> corpus -> times
    held = []

    def record(src, sid, toks, text, why):
        """The pool entry of a sentence, or None if it is dropped (and the statistics say why)."""
        st = stats[src]
        first = next((t for t in toks if t[1] not in PUNCT), None)
        if not why and src == "ct" and first and first[1] == "VB" and "IMP" in first[2].split("."):
            why = "instruction in a coursebook"       # Skriv ..., Läs ..., Lyssna ...: the book talking to the student
        keys, tokens, pattern, used, extra = set(), [], [], [], []
        if not why:
            for word, pos, msd, lex, _, compound in toks:
                if pos in PUNCT:
                    continue
                if pos == "PM":
                    tokens.append((word, pos, msd, "")); extra.append((False, [])); pattern.append("N"); continue
                lemgrams = [x for x in lex.strip("|").split("|") if x]
                if not lemgrams and pos in NO_ENTRY_OK and word.isalpha():
                    lemgrams = [word.lower() + "..xx.1"]
                if not lemgrams:
                    why = "word without a SALDO entry"; break
                extra.append((compound, list(lemgrams)))
                if pos == "VB" and "SFO" in msd:       # finns is finnas, not a passive of finna
                    lemgrams.sort(key=lambda x: not x.split("..")[0].endswith("s"))
                k = common.key(lemgrams[0])
                keys.add(k); pattern.append(word.lower()); used.append((k, word.lower(), pos, msd))
                tokens.append((word, pos, msd, k.rsplit("/", 1)[0]))
        if not why and text.lower() in seen:
            why = "duplicate"
        if why:
            st["dropped: " + why] += 1
            if len(examples[why]) < 4 and why != "length":
                examples[why].append(text)
            return None
        seen.add(text.lower()); st["kept"] += 1
        for k, form, pos, msd in used:
            forms[k][form] += 1
            if slot(pos, msd, k):
                parts[k][slot(pos, msd, k)][form] += 1
            if pos == "NN" and k.endswith("/nn") and ".SIN." in msd and msd.split(".")[1] in ("UTR", "NEU"):
                gender[k][msd.split(".")[1]] += 1
        return dict(id=f"{src}:{sid}", src=src, sv=text, nw=len(tokens), keys=sorted(keys),
                    feats=sorted(features(tokens, vclass, extra) + (["question"] if text.endswith("?") else [])),
                    pat=" ".join(pattern))

    def rows():
        for src, path in common.CORPORA.items():
            for sid, toks in sentences(path):
                stats[src]["sentences in corpus"] += 1
                text = rebuild_text(toks)
                plain = [(t[0], t[1], t[2], "") for t in toks]
                why = reject_reason(text, plain, cfg, reporting)
                if not has_finite_verb(plain):
                    phrase = " ".join(t[0].lower() for t in plain if t[1] not in PUNCT)
                    said[phrase][src] += 1
                    if why == "no finite verb" and not reject_reason(text, plain, cfg, reporting, need_verb=False):
                        held.append((src, sid, toks, text, phrase)); continue
                row = record(src, sid, toks, text, why)
                if row:
                    yield row
        done = set()                                 # a phrase enters once: "God natt." and "God natt!" are one
        for src, sid, toks, text, phrase in held:
            often = sum(said[phrase].values()) >= cfg["phrase_min_count"] and len(said[phrase]) >= cfg["phrase_min_corpora"]
            row = record(src, sid, toks, text, "no finite verb" if not often else "duplicate" if phrase in done else None)
            if row:
                done.add(phrase)
                stats[src]["of these: fixed phrase without a verb"] += 1
                yield row

    n = common.write_jsonl(common.POOL, rows())
    json.dump({k: [f for f, _ in sorted(c.items(), key=lambda x: (-x[1], x[0]))[:4]] for k, c in sorted(forms.items())},
              open(common.FORMS, "w", encoding="utf-8"), ensure_ascii=False)
    best = lambda c: sorted(c.items(), key=lambda x: (-x[1], x[0]))[0][0]
    json.dump({k: dict(parts=[best(parts[k][s]) for s in sorted(parts[k])],
                       gender={"UTR": "en", "NEU": "ett"}[best(gender[k])] if gender[k] else "")
               for k in sorted(set(parts) | set(gender))},
              open(common.PARTS, "w", encoding="utf-8"), ensure_ascii=False)
    common.REPORTS.mkdir(parents=True, exist_ok=True)
    with open(common.REPORTS / "extract.md", "w", encoding="utf-8") as f:
        f.write("# Sentence pool\n\nGenerated by `python3 -m svenska extract`. Do not edit.\n")
        for src, st in stats.items():
            f.write(f"\n## {common.CORPORA[src].name}\n\n| | sentences |\n|---|---|\n")
            for k in ["sentences in corpus", "kept"] + sorted(x for x in st if x.startswith("of these")) + sorted(x for x in st if x.startswith("dropped")):
                f.write(f"| {k} | {st[k]} |\n")
        f.write("\n## Examples of dropped sentences\n\n")
        for why, ex in sorted(examples.items()):
            f.write(f"- **{why}**: " + " / ".join(ex) + "\n")
    print(f"extract: {n} sentences kept -> {common.POOL.relative_to(common.ROOT)}")
