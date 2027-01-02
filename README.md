# svenska

Builds the sentence material for a Swedish course for English speakers: 80 small units,
each with 28 new words and 100 example sentences written by Swedish authors.

**Try the course: https://jandekort.github.io/Svenska/**

It is deliberately small: five steps, plain Python with no dependencies, a course build in
under a minute, and one agent role.

## Pipeline overview: deterministic steps and one agent step

    raw/ -> extract -> pool -> plan -> words per unit -> choose -> 200 candidates per unit
         -> judge -> verdicts -> finalize -> 100 sentences per unit -> docs/course.js

- Everything up to the candidates is deterministic: the same raw files and config always
  give the same candidates.
- Judging is the only step that is not a script. A verdict belongs to a sentence, not to a
  unit, and sentences never change, so a verdict never expires.
- A change of config therefore costs only the candidates that were never judged before.

### An example: four sentences through the pipeline

| | Sentence in a corpus |
|---|---|
| A | *Mamma satt och drack kaffe.* |
| B | *Heidi, till vänster, är tio år nu.* |
| C | *Korv, köttbullar och skinka.* |
| D | *Det är ett problem, säger Demokratiutredningen.* |

**1. Extract** reads the tags (grammatical annotations) that the corpus gives every word, and keeps the sentences that can stand alone.

- Sentence A is kept. *satt* and *drack* are tagged as past forms of *sitta* and *dricka*,
  so Sentence A is stored with the words *mamma, sitta, och, dricka, kaffe* and the grammar
  "irregular past".
- Sentence B is kept, with the words *till, vänster, vara, tio, år, nu*.
- Sentence C has no verb, so it is a fragment: dropped.
- Sentence D ends in "..., säger X", so it leans on a speaker: dropped.

**2. Plan** gives every word a unit. Words that make many sentences usable come first, and
a chapter's theme words go to that chapter: *och* 1, *sitta* 4, *mamma* 11, *kaffe* 14,
*dricka* 16, *vänster* 19.

**3. Choose** puts a sentence in the first unit where all its words are known and its
grammar is open. Each unit gets 200 such candidates.

- Sentence A: the words are known from unit 16, but the irregular past opens in unit 44.
  Candidate of unit 44.
- Sentence B: its last word arrives in unit 19. Candidate of unit 19.

**4. Judge**, the agent judges (keep/reject) and translates each candidate sentence. Each verdict is one line in `verdicts/`, and stored under the id the sentence has in its corpus.

- Sentence A: accepted, with the translations "Mom sat and drank coffee." and "Mum sat and
  drank coffee."
- Sentence B: rejected, with the reason "needs context: caption to an unseen picture".

**5. Finalize** keeps 100 of a unit's accepted sentences. Unit 44 has 161; sentence A is
among the 100 and goes into `docs/course.js`. The place sentence B would have had goes to
another candidate.

The unit numbers are those of the current build. They shift when the plan changes; the
verdicts on A and B stay.

## Folders

    raw/       source data, downloaded, never edited, checked by checksum    not in git
    config/    the decisions: outline, themes, settings, grammar notes, exclusions
    verdicts/  the judge's verdict on each candidate sentence, written once
    build/     generated; delete it and rebuild at any time
    docs/      the course interface: index.html, and course.js which finalize generates
    svenska/   the code;  tests/  the tests;  .claude/agents/judge.md  the judge

Change the course by changing `config/`. Nobody edits `build/`. Nothing is ever repaired:
a doubtful sentence is dropped and the next one is used.

## Commands

Python 3.11 or newer. Nothing to install.

    python3 -m svenska <step> [<step> ...]
    python3 -m unittest                      # needs the file tests/__init__.py

| Step | Reads | Writes | Time |
|---|---|---|---|
| `verify` | `raw/SHA256SUMS` | nothing; fails if a raw file is missing or changed | 5 s |
| `extract` | the four corpora, Sen*Lex | `build/cache/` (sentence pool, word forms), `reports/extract.md` | 7 min |
| `plan` | pool, `config/` | `build/plan.json`, `build/vocabulary.tsv`, `reports/plan.md` | 8 s |
| `choose` | pool, plan | `build/candidates/uNN.jsonl` | 35 s |
| `finalize` | candidates, `verdicts/`, grammar notes | `build/units/uNN.jsonl`, `docs/course.js`, `reports/status.md`; exit 1 on errors | 1 s |

`course` runs `plan choose finalize`. `all` runs everything.
`python3 -m svenska todo 12` prints the candidates of unit 12 that have no verdict yet.

### After a change, run

| Changed | Run | Judging |
|---|---|---|
| raw files, `[sentences]` in the settings, `svenska/extract.py` | `all` | what `todo` lists |
| outline (`opens`, `practise`), themes, exclusions, other settings | `course` | what `todo` lists |
| unit or chapter titles only | `course` | none |
| grammar notes, verdicts | `finalize` | none |

### Rebuild from nothing

1. Put the six raw files in `raw/` (names and download links in `raw/README.md`).
2. `python3 -m svenska verify`
3. `python3 -m svenska all`
4. Judge every unit for which `todo` lists sentences (see "Judging"). With the verdicts
   from the repository there are none, and the course comes out identical.
5. `python3 -m svenska finalize`, read `build/reports/status.md`, commit `verdicts/` and
   `docs/`.

## The steps in detail

**1. Extract.** The corpora come from Språkbanken with every word already analysed: part
of speech, inflection, dictionary form. This step reads those annotations; no tagger runs
here. It keeps sentences of 2 to 10 words that can stand alone and whose nouns, verbs and
participles are all in the SALDO dictionary. It also notes which grammar each sentence
shows. "Stand alone" means:

- a capital letter and final punctuation, no quotation, no digits, few names;
- no reporting clause ("..., säger Anna") and no opening such as "Men" or "Därför";
- a finite verb. A sentence without one is kept only as a fixed phrase: its words must
  occur as a whole sentence at least 5 times, in at least 2 of the corpora (*Hej då. Tack
  så mycket!*). Both numbers are in the settings;
- not a coursebook sentence that begins with an imperative: that is the book talking to
  the student (*Skriv ...*).

**2. Plan.** Decides which words each unit teaches. A word qualifies if it has a level A1,
A2 or B1, is not in `config/exclude.txt`, and the pool has sentences for it. The level is
the first CEFR level at which Swedish coursebooks use the word (Sen*Lex); for about 450
common words that Sen*Lex does not list separately (*en, börja, efter*), the Kelly list's
level is used. Units are filled one word at a time, always taking the word with the best
score: how many sentences it makes usable right now, weighted up if it is on a theme list
of the unit's chapter, weighted by level, and held back if it belongs to a later chapter's
theme. A2 words start at unit 21, B1 at unit 46. A word on a unit's `practise` list is
taught in that unit at the latest. Words are tracked as `lemma/class` (`hund/nn`,
`äta/vb`; all function words are `/x`), so *hundarna* counts as `hund/nn` and the noun
*skola* is not the verb *skola* (*ska*). Names are free.

**3. Choose.** A sentence belongs to the first unit where all its words are known and all
its grammar is open. Each unit proposes 200 candidates in a fixed order:

1. sentences covering each new word (one for every word, then a second, up to five);
2. sentences showing what the unit opens or practises (40, shared between its points);
3. sentences on the chapter's theme, until 100 of the candidates are on theme;
4. the rest.

Within each of these, sentences on the chapter's theme come first, then sentences of the
preferred length, and the corpora alternate. A sentence is on theme when it contains a noun
from the chapter's theme lists. For 2 and 3, sentences that became usable in an earlier
unit and were never proposed may be used too. No sentence is a candidate in two units.

**4. Judge.** One agent pass per unit accepts or rejects each candidate and translates the
accepted ones. The code can check words and grammar; only the judge checks that a sentence
is natural, stands alone and is suitable.

**5. Finalize.** Of the accepted candidates a unit keeps 100: first the sentences that a new
word still needs (three per word) or that a grammar point still needs (30, shared between
the unit's points); then the rest, those on the chapter's theme before the others, each in
candidate order. The same step checks everything and writes `reports/status.md`.

## Judging

With Claude Code. The agent's instructions are in `.claude/agents/judge.md`.

One unit:

    Use the judge agent on unit 12.

The agent runs `python3 -m svenska todo 12`, appends one line per listed sentence to
`verdicts/u12.jsonl`, runs `finalize` and reports.

Many units, in parallel:

    Use the judge agent on every unit for which python3 -m svenska todo NN lists at least
    one sentence, in parallel, one agent per unit. Each agent must judge exactly the
    sentences its todo lists, no others, and must not run finalize. When all are done, run
    python3 -m svenska finalize once yourself and report a table with candidates judged,
    accepted, rejected and final count per unit, plus the error count from that final run.

- One pass; no rounds. Spare candidates absorb the rejections. A unit that still ends below
  100 is reported and left: raise `candidates_per_unit`, or accept the shorter unit.
- Verdicts are looked up by sentence id in all files of `verdicts/`. A sentence that moves
  to another unit keeps its verdict.
- If a sentence has two verdicts, the first counts and `status.md` gives a warning.
- To overrule an accepted sentence yourself, add `{"id": "..."}` to `verdicts/human.jsonl`.

## The curriculum is in config/

**`outline.toml`**: 16 chapters of 5 units. Per unit:

- `focus`: the title. Only text.
- `opens`: grammar features allowed from that unit on. Moving a feature to another unit
  changes when that grammar may appear.
- `practise` (optional): grammar features or words (written as in the vocabulary,
  `"ligga/vb"`) that the unit's sentences must show.

**A unit's title is a promise, and the outline keeps it.** A title that names a topic comes
with `opens` or `practise`. A unit without either is titled "vocabulary". The check is in
`status.md`: the column *on topic* counts the final sentences that show what the unit
opens or practises, and a fully judged unit with fewer than 15 gets a warning. The chapter
titles name what the chapter's theme lists make its sentences about.

**`themes.toml`**: word lists per theme, used twice. In planning, a listed word is favoured
in chapters with that theme. In choosing, a sentence containing a listed noun counts as on
theme (`theme_first` and `min_theme` in the settings; `false` and `0` switch this off).

**`settings.toml`**: every number. Sentence length, level windows, words per unit, theme
weight, corpus weights, candidates per unit.

**`grammar.toml`**: a short note per unit with a grammar topic: one or two sentences and
one or more tables of forms. `finalize` adds up to three short sentences of the unit that
show the topic. A note may name its own with `examples = ["<sentence id>", ...]`: accepted
candidates of that unit (`build/candidates/uNN.jsonl` has the ids). A named example that
is no longer one gives a warning and is replaced by an automatic one.

**`exclude.txt`**: words never taught: classroom terms (*verb*, *vokal*) and words unwanted
for their subject.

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
| `v4` | past and supine, strong and irregular verbs | 44 |
| `refl` | reflexive *sig* | 46 |
| `cond` | *skulle*, *vore* | 47 |
| `imp` | imperative | 48 |
| `pcprf`, `pass`, `pcprs` | past participle, passive, present participle | 66, 67, 68 |

Features that are only practised and never restrict placement: `question`, `pron3` (*den,
det, de, dem* as pronouns), `advpos` (*inte, alltid* after the verb of a main clause),
`subadv` (the same adverbs before the verb of a subordinate clause), `detadj` (*den stora
bilen*), `advcmp` (comparative or superlative adverb), `attr` (adjective before a noun),
`reladv` (*där, dit* as relative adverbs), `compound` (see `is_compound` in
`svenska/extract.py`), `partverb` (*tycka om, komma ihåg*), `idiom` (other fixed
expression).

Four traps, each of which once removed words from the course without any error:

- **No dictionary entry.** The corpora give none to some very common words (relative
  *som*, *många*, *varje*, the ordinals *första*, *tredje*). Function words, adjectives and
  ordinals without an entry are kept under their written form; a noun, verb or participle
  without an entry drops the sentence.
- **No level.** A word without a level is never taught, and every sentence containing it
  is unusable. Give it one in `[extra_levels]` in the settings.
- **One letter.** Coursebooks list the letters of the alphabet as words, so one-letter
  words are left out, except *i* and *ö* (`ONE_LETTER_WORDS` in `svenska/plan.py`).
- **No conjugation.** A verb's class comes from Sen*Lex; `[verb_class_override]` in the
  settings corrects it. A verb without a class waits for the unit that opens `v4`, so
  check each new verb. The table lists about 60 regular verbs (*börja, köpa, tala*), and
  eleven very common irregular ones (*vara, ha, komma, gå, få, göra, säga, se, bli, ta,
  skola*) that are treated as first conjugation, so that *var* and *hade* arrive at unit
  22.

Verbs that only exist with -s (*finnas, hoppas, trivas*) are ordinary verbs, not passives.

## The course interface

Open `docs/index.html` in a browser (double-click; no server needed). It reads `course.js`
in the same folder, which `finalize` rewrites every time. `docs/` is self-contained and is
served as a static site by GitHub Pages.

- **Outline.** Chapters and units, with how many sentences you have learnt. Units with a
  grammar note are printed bold.
- **Unit page.** Practice settings, the grammar note, and two closed lists: the new words
  and all sentences. A noun is shown with *en* or *ett* (from Sen*Lex, else the Kelly
  list, else the corpus tags), a verb with *att*, then the forms in dictionary order as
  far as the corpora have them: *att stanna · stannar, stannade, stannat*.
- **Practice.** Five kinds of exercise: type the Swedish, type the missing word, build the
  Swedish from tiles, type the English, build the English (off by default). A sentence
  answered correctly at the first attempt counts as learnt; a missed one comes back at
  the end. An answer that is right except for å, ä, ö counts, unless "Strict" is on.
  Results stay in the browser.
- **Sound.** The browser reads Swedish aloud with the device's own Swedish voice; the
  "Sound" button during practice switches it. If it sounds English, set the system's
  speech language to Swedish (macOS: System Settings, Accessibility, Read & Speak).
- **Flags.** "Flag sentence" marks a sentence you want out; "Download flags" gives lines to
  append to `verdicts/human.jsonl`.

## Sources and credit

`CREDITS.md` has the full attribution, with links and licences. The interface shows the
same credits. If you add or change a source, update `CREDITS.md` and the credits section
in `docs/index.html` together. On the Kelly list, see `raw/README.md`.

| What | Source | Licence |
|---|---|---|
| Sentences | LäSBarT, 8 Sidor, COCTAILL and Bonnier novels I corpora, Språkbanken Text, University of Gothenburg | CC BY 4.0 |
| Word levels, inflection classes, noun gender | Sen*Lex (Lindström Tiedemann, Alfter, Volodina), Språkbanken Text | CC BY 4.0 |
| Word levels, fallback | Swedish Kelly list (Volodina, Johansson Kokkinakis), Språkbanken Text | See `CREDITS.md` |
| Chapter themes and order of grammar (the chapter titles are ours) | Swedish Basic Course, Foreign Service Institute, U.S. Department of State, 1982 | Public domain |

English translations are made in step 4 with an AI model and are not part of the corpora.

## Known limits

- The corpus annotation is automatic. A small share of words is misanalysed, so a sentence
  can slip into a unit before its grammar is taught. The judge is told to reject these.
- Each source has its bias, and the judge is told to reject the results: 8 Sidor is a
  newspaper (events and people), COCTAILL is coursebooks (exercise material), the Bonnier
  novels are from 1976-77 (dated or colloquial spelling).
- A chapter's theme shows in about 60% of its sentences: every unit must also practise
  its 28 new words, and many of those are not theme words.
- A word is rarely repeated after its own unit: sentences are chosen for a unit's new
  words, and older words come along by chance.
- Words above B1 are never taught, so over 40% of the pool is unused.
- A theme word waits for its chapter. *Kött* and *fisk* therefore come at unit 41 and
  *hund* at 39, although they are beginner words. Lower `later_theme_weight` towards 1.0
  to loosen this, at the price of weaker themes.
- The course trains reading and writing. Speech is a synthetic voice, and there are no
  dialogues. Clock time, directions and the imperative are thin, because the sources
  rarely have them (units 8, 19 and 48).
- Only the judge checks naturalness and translation. Before relying on the course, have a
  Swedish speaker read a sample.
