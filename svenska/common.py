"""Paths, settings, the outline, and small helpers shared by every step."""
import gzip, hashlib, json, sys
from pathlib import Path

if sys.version_info < (3, 11):
    sys.exit("Python 3.11 or newer is required (for the built-in TOML reader).")
import tomllib

ROOT = Path(__file__).resolve().parent.parent
RAW, CONFIG, BUILD, VERDICTS = ROOT / "raw", ROOT / "config", ROOT / "build", ROOT / "verdicts"
# Sentence corpora, by the short code that starts every sentence id. The order matters in one
# place: when two corpora contain the same sentence, the first one listed keeps it.
CORPORA = {"lb": RAW / "lasbart.xml.bz2", "8s": RAW / "attasidor.xml.bz2",
           "ct": RAW / "coctaill.xml.bz2", "r1": RAW / "romi.xml.bz2"}
SOURCE = {"lb": "LäSBarT", "8s": "8 Sidor", "ct": "COCTAILL", "r1": "Bonnier novels"}
SENLEX = RAW / "sen-lex.csv"
KELLY = RAW / "kelly.xml"
POOL = BUILD / "cache" / "pool.jsonl.gz"
FORMS = BUILD / "cache" / "forms.json"
PARTS = BUILD / "cache" / "parts.json"
PLAN = BUILD / "plan.json"
REPORTS = BUILD / "reports"
SITE = ROOT / "docs"          # the course interface; finalize writes course.js next to index.html
OPEN_CLASSES = ("nn", "vb", "av", "nl")


def settings():
    return tomllib.loads((CONFIG / "settings.toml").read_text(encoding="utf-8"))


def themes():
    """config/themes.toml: {theme name: [lemma, ...]}."""
    return tomllib.loads((CONFIG / "themes.toml").read_text(encoding="utf-8"))


def outline():
    """The 80 units in order, and the unit at which each grammar feature opens."""
    data = tomllib.loads((CONFIG / "outline.toml").read_text(encoding="utf-8"))
    units, gates = [], {}
    for c, ch in enumerate(data["chapter"], 1):
        for u in ch["units"]:
            n = len(units) + 1
            units.append(dict(unit=n, chapter=c, title=ch["title"], themes=ch["themes"],
                              focus=u["focus"], opens=u["opens"], practise=u.get("practise", [])))
            for f in u["opens"]:
                if f in gates:
                    sys.exit(f"outline.toml: feature '{f}' is opened twice")
                gates[f] = n
    return units, gates


def key(lemgram: str):
    """SALDO lemgram -> vocabulary key.  'hund..nn.1' -> 'hund/nn',  'på..pp.1' -> 'på/x'.
    Open classes keep their class; all function-word classes share /x."""
    lemma, _, rest = lemgram.partition("..")
    cls = rest.split(".")[0][:2]
    return f"{lemma}/{cls if cls in OPEN_CLASSES else 'x'}"


def gate_of(feats, gates):
    """First unit in which a sentence with these grammar features is allowed."""
    return max([gates[f] for f in feats if f in gates], default=1)


def read_jsonl(path):
    opener = gzip.open if str(path).endswith(".gz") else open
    with opener(path, "rt", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                yield json.loads(line)


def write_jsonl(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    if str(path).endswith(".gz"):          # mtime=0 keeps the output byte-identical between runs
        with open(path, "wb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as gz:
            for r in rows:
                gz.write((json.dumps(r, ensure_ascii=False) + "\n").encode("utf-8")); n += 1
    else:
        with open(path, "w", encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n"); n += 1
    return n


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()
