# svenska

Builds the sentence material for a Swedish course for English speakers: 80 small units,
each with about 28 new words and 100 example sentences written by Swedish authors.

**Try the course: https://jandekort.github.io/Svenska/**

It is deliberately small: five steps, plain Python with no dependencies, a full course
build in under a minute, and one agent role.

## The rule

    raw/       source data, downloaded, never edited, checked by checksum
    config/    the decisions: outline, themes, settings
    verdicts/  the judge's verdict on each candidate sentence, written once
    build/     generated; delete it and rebuild at any time
    docs/      the course interface: index.html, and course.js which finalize generates

Change the course by changing `config/`. Nobody edits `build/`. Nothing is ever repaired:
a doubtful sentence is dropped and the next one is used.

## Setup

Python 3.11 or newer. Nothing to install.

1. Put the six raw files in `raw/` (names and download links in `raw/README.md`).
2. `python3 -m svenska verify` confirms they are the files this was built against.
3. `python3 -m unittest` runs the tests.

`extract` is the one slow step. It need only be run again when you change `[sentences]` in
the settings, `svenska/extract.py`, or the raw files.

## Commands

    python3 -m svenska <step> [<step> ...]

| Step | Reads | Writes | Time |
|---|---|---|---|
| `verify` | `raw/SHA256SUMS` | nothing; fails if a raw file is missing or changed | 5 s |
| `extract` | the four corpora, Sen*Lex | `build/cache/` (sentence pool), `reports/extract.md` | 8 min |
| `plan` | pool, `config/` | `build/plan.json`, `build/vocabulary.tsv`, `reports/plan.md` | 8 s |
| `choose` | pool, plan | `build/candidates/uNN.jsonl` | 35 s |
| `finalize` | candidates, `verdicts/` | `build/units/uNN.jsonl`, `docs/course.js`, `reports/status.md`; exit 1 on errors | 1 s |

`course` runs `plan choose finalize`. `all` runs everything.
`python3 -m svenska todo 12` prints the candidates of unit 12 that have no verdict yet.

## How it works

**1. Extract.** The corpora come from Språkbanken with every word already analysed: part
of speech, inflection, dictionary form. This step reads those annotations; no tagger runs
here. It keeps sentences of 2 to 10 words that can stand alone (a finite verb, a capital
letter and final punctuation, no quotation, no reporting clause such as "..., säger Anna",
not a continuation starting with "Men" or "Därför", few names, no digits) and whose nouns,
verbs and participles are all in the SALDO dictionary. It also notes which grammar each
sentence shows. `reports/extract.md` counts what was dropped and why.

**2. Plan.** Decides which words each unit teaches. A word is a candidate if it has a
level A1, A2 or B1 and the pool has sentences for it. The level is the first CEFR level at
which Swedish coursebooks use the word (Sen*Lex); for about 450 common words that Sen*Lex
does not list separately (*en, börja, köpa, efter*), the Kelly list's level is used.
Units are filled one word at a time, always taking the word with the best score:
how many sentences it makes usable right now, weighted up if it is on a theme list of
the unit's chapter, weighted by level (A1 before A2 before B1), and held back if it
belongs to a later chapter's theme. A2 words start at unit 21, B1 at unit 46.
Words are tracked as `lemma/class` (`hund/nn`, `äta/vb`; all function words are `/x`),
so *hundarna* counts as `hund/nn` and the noun *skola* is not the verb *skola* (*ska*).
Names are free.

**3. Choose.** A sentence belongs to the first unit where all its words are known and all
its grammar is open. Each unit proposes 200 candidates in a fixed order:

1. sentences covering each new word (one for every word, then a second for every word, up
   to five);
2. sentences showing what the unit opens or practises;
3. sentences on the chapter's theme, until 100 of the candidates are on theme;
4. the rest.

Within each of these, sentences on the chapter's theme come first, then sentences of the
preferred length, and the corpora alternate. A sentence is on theme when it contains a noun
from the chapter's theme lists. For steps 2 and 3, sentences that became usable in an
earlier unit and were never proposed may be used too; they contain only words the learner
already knows. No sentence is a candidate in two units.

**4. Judge** (the only step that is not a script). One agent pass per unit accepts or
rejects each candidate and translates the accepted ones. See "Judging" below.

**5. Finalize.** Of the accepted candidates a unit keeps 100: first the sentences that a new
word still needs (three per word) or that a grammar point still needs (30, shared between
the unit's points); then the rest, those on the chapter's theme before the others, each in
candidate order. The same step checks everything and writes `reports/status.md`.

## The curriculum is in config/

`config/outline.toml`: 16 chapters of 5 units. For each unit a `focus` (for people) and
`opens`: the grammar features allowed from that unit on. Moving a feature to another unit
changes when that grammar may appear. Optionally `practise`: grammar features or words
(written as in the vocabulary, `"ligga/vb"`) that the unit's sentences must show. Nothing is
held back for it; candidates for it may also come from sentences that became usable in an
earlier unit and were never proposed. A listed word that is not yet taught is taught in
that unit.

**A unit's title is a promise, and the outline keeps it.** `focus` is only text. A title
that names a topic must come with something that enforces it: `opens` or `practise` for
grammar, a `practise` list of words for a vocabulary topic (as in chapter 16: the words
are then taught in that unit whatever else changes in the plan, and its sentences show
them). A unit without either is titled "vocabulary", "consolidation" or "reading". The check is in
`build/reports/status.md`: the column *on topic* counts the final sentences that show what
the unit opens or practises, and a fully judged unit with fewer than 15 gets a warning.

`config/themes.toml`: word lists per theme. They are used twice. In planning, a listed word
is favoured in chapters with that theme, but only planned if its level and sentence support
allow. In choosing sentences, a sentence containing a listed noun counts as on theme
(`theme_first` and `min_theme` in the settings; set them to `false` and `0` to switch the
theme preference off). The
lists are a draft; edit them freely.

`config/settings.toml`: every number. Sentence length, level windows, words per unit,
theme weight, candidates per unit.

`config/grammar.toml`: a short grammar note per unit with a grammar topic: one or two
sentences and one or more tables of forms. The interface shows it behind the "Grammar"
button on the unit page and during practice. Examples are not written in the file:
`finalize` adds up to three short sentences of the unit that show the topic. The notes were
written for this course; edit them freely, then run `python3 -m svenska finalize`.

`config/exclude.txt`: words never taught (classroom terms such as *verb*, *vokal*).

After any edit: `python3 -m svenska course`, then read `build/reports/plan.md`.
A change that moves words between units changes the candidates; verdicts already given
stay valid for the sentences they were given to, wherever those sentences end up.

## Grammar features

Detected from the corpus annotation in `svenska/extract.py`. A feature restricts placement
only if some unit in the outline opens it.

| Feature | Meaning | Opens at unit |
|---|---|---|
| `inf` | infinitive | 4 |
| `def` | definite singular noun | 6 |
| `objpron` | object pronoun: mig, dig, honom | 7 |
| `plur` | indefinite plural noun | 11 |
| `rel` | relative *som* | 12 |
| `adjdef` | adjective in the definite form | 16 |
| `demo` | den här, det där, denna | 17 |
| `poss`, `gen` | possessive pronoun; genitive -s | 21 |
| `v1` | past and supine, first conjugation | 22 |
| `defplur` | definite plural noun | 31 |
| `ord` | ordinal number | 34 |
| `v2`, `v3` | past and supine, second and third conjugation | 38, 39 |
| `cmp` | comparative and superlative | 41 |
| `refl` | reflexive *sig* | 46 |
| `cond` | *skulle*, *vore* | 47 |
| `imp` | imperative | 48 |
| `v4` | past and supine, strong and irregular verbs | 61 |
| `pcprf`, `pass`, `pcprs` | past participle, passive, present participle | 66, 67, 68 |

Features that are only practised (`practise` in the outline) and never restrict placement:

| Feature | Meaning |
|---|---|
| `question` | the sentence is a question |
| `pron3` | *den*, *det*, *de*, *dem* as pronouns |
| `advpos` | *inte*, *alltid* and the like after the verb of a main clause |
| `subadv` | the same adverbs before the verb of a subordinate clause |
| `detadj` | *den stora bilen*: article, adjective, definite noun |
| `advcmp` | comparative or superlative adverb |
| `attr` | adjective directly before a noun |
| `reladv` | *där*, *dit* as relative adverbs |
| `compound` | compound noun |
| `partverb` | verb with a particle: *tycka om*, *komma ihåg* |
| `idiom` | other fixed expression of several words |

The corpora give no dictionary entry to some very common words (relative *som*, *många*,
*varje*, *vilken*). Function words and adjectives without an entry are kept under their
written form; a noun, verb or participle without an entry still drops the sentence.

A verb's conjugation comes from Sen*Lex. Ten very common irregular verbs (*vara, ha, komma,
gå, få, göra, säga, se, bli, ta*) are treated as first conjugation, so *var* and *hade* arrive
at unit 22 and not at unit 61; see `[verb_class_override]` in the settings.
Verbs that only exist with -s (*finnas, hoppas, trivas*) are ordinary verbs, not passives.

## Judging

With Claude Code, per unit:

    Use the judge agent on unit 1.

The agent runs `python3 -m svenska todo 1` to list the candidates of the unit that have no
verdict yet, appends one line for each to `verdicts/u01.jsonl`, runs `finalize`, and
reports. One pass; no rounds. Spare candidates absorb the rejections. If a unit still ends
below 100, it is reported and left: raise `candidates_per_unit`, or accept the shorter unit.

Verdicts are looked up by sentence id in all files of `verdicts/`, so the file a verdict
sits in does not matter: after a change of plan, a sentence that moves to another unit
keeps its verdict and is not judged again.

A verdict belongs to a sentence, and sentences never change, so a verdict never expires.
To overrule an accepted sentence yourself, add `{"id": "..."}` to `verdicts/human.jsonl`.

## The course interface

Open `docs/index.html` in a browser (double-click; no server needed).

- **Outline.** The 16 chapters and 80 units, each with its topic, how many sentences it
  has, and how many of them you have learnt. Units with a grammar topic are printed bold;
  the others ("vocabulary", "consolidation", "reading") are printed lighter.
- **Unit page.** The practice settings, a "Grammar" button that opens the unit's grammar
  note, and two lists that start closed: the unit's new words with their common forms, and
  all its sentences with translations.
- **Practice.** Five kinds of exercise, chosen on the unit page:
  type the Swedish sentence from its English; type the missing word (the unit's new word is
  left out of the sentence); build the Swedish sentence from tiles, where the extra tiles are
  near misses such as other forms of the same word; type the English; build the English
  (off by default). Typed answers ignore capitals and punctuation, and any Swedish sentence
  of the unit with the same English is accepted. A Swedish answer that is right except for
  å, ä, ö counts as correct but is shown in yellow, with the misspelled words highlighted
  in their correct spelling; the switch "Strict about å, ä, ö" turns that leniency off. A missed sentence comes back at the end of
  the session, up to twice. The score counts first attempts. An empty answer may be handed
  in ("Show answer"); it counts as a miss. A sentence answered correctly at the first attempt
  counts as learnt; the unit page and the outline show how many of a unit's sentences are
  learnt, and the order "Not yet learnt first" (the default) asks the others first. The grammar note can be opened
  during practice too. Results and the chosen
  settings are remembered in the browser.

The page reads `course.js` in the same folder, which `finalize` rewrites every time, so it
always shows the current course. `docs/` is self-contained, so it can be served as a
static site (for example GitHub Pages from the `docs` folder). A published site makes the
sentences public: credit the sources as listed below, and see `raw/README.md` on the Kelly list. Each view has its own address (`#unit=6`, `#practice=6`), and the
browser's Back button works.

"Flag sentence" during practice marks a sentence you want out; "Download flags" at the end
gives lines to append to `verdicts/human.jsonl`.

## Reports

| File | Answers |
|---|---|
| `build/reports/plan.md` | Which words does each unit teach, and how many sentences does it have? |
| `build/vocabulary.tsv` | The same as a table, with level, theme mark and usual written forms |
| `build/reports/extract.md` | What is in the pool, and what was dropped? |
| `build/reports/status.md` | How far is each unit: candidates, judged, rejected, final, on topic, on theme; errors and warnings |

## Sources and credit

`CREDITS.md` has the full attribution for every source, with links and licences. The same
credits are shown to learners: a footer on every page of the interface, a "Sources and
licences" page, and the corpus and sentence id beside each sentence. If you add or change
a source, update `CREDITS.md` and the credits section in `docs/index.html` together.

| What | Source | Licence |
|---|---|---|
| Sentences | LäSBarT, 8 Sidor, COCTAILL and Bonnier novels I corpora, Språkbanken Text, University of Gothenburg | CC BY 4.0 |
| Word levels, inflection classes | Sen*Lex (Lindström Tiedemann, Alfter, Volodina), Språkbanken Text | CC BY 4.0 |
| Word levels, fallback | Swedish Kelly list (Volodina, Johansson Kokkinakis), Språkbanken Text | See `CREDITS.md` |
| Chapter themes and order of grammar | Swedish Basic Course, Foreign Service Institute, U.S. Department of State, 1982 | Public domain |

English translations are made in step 4 with an AI model and are not part of the corpora.

## Known limits

- The corpus annotation is automatic. A small share of words is misanalysed, so a sentence
  can slip into a unit before its grammar is taught. The judge is told to reject these.
- 8 Sidor is a newspaper: even filtered, many sentences are about events and people. Expect
  the judge to reject a fair share of them, more in later units.
- COCTAILL is a corpus of coursebooks: some of its sentences are exercise material
  (instructions, gap texts, scrambled words). The Bonnier novels are from 1976-77: some
  sentences are dated, colloquially spelt or unsuitable. The judge is told to reject both.
- A chapter's theme shows in a good half of its sentences, not in all: every unit must also
  practise its 28 new words, and many of those are not theme words.
- The planner optimises for usable sentences, so within a chapter the themed words tend to
  come in the first units and general words after them.
- Words above B1 are never taught, so about half of the pool is unused.
- A theme word waits for its chapter. *Kaffe* and *hund* therefore come late (units 41 and 37),
  although they are beginner words. Lower `later_theme_weight` towards 1.0 to loosen this.
- Only the judge checks naturalness and translation. Before relying on the course, have a
  Swedish speaker read a sample.
