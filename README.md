# svenska

Builds the sentence material for a Swedish course for English speakers: 80 small units,
each with about 28 new words and 100 example sentences written by Swedish authors.

**Try the course: https://jandekort.github.io/Svenska/**

It is deliberately small: five steps, plain Python with no dependencies, a course build in
under a minute, and one agent role.

## Overview

    raw/ -> extract -> pool -> plan -> words per unit -> choose -> 200 candidates per unit
         -> judge -> verdicts -> finalize -> 100 sentences per unit -> docs/course.js

- Everything up to the candidates is deterministic: the same raw files and config always
  give the same candidates.
- Judging is the only step that is not a script. A verdict belongs to a sentence, not to a
  unit, and sentences never change, so a verdict never expires.
- A change of config therefore costs only the candidates that were never judged before.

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
| `extract` | the four corpora, Sen*Lex | `build/cache/` (sentence pool), `reports/extract.md` | 8 min |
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

## How it works

**1. Extract.** The corpora come from Språkbanken with every word already analysed: part
of speech, inflection, dictionary form. This step reads those annotations; no tagger runs
here. It keeps sentences of 2 to 10 words that can stand alone (a finite verb, a capital
letter and final punctuation, no quotation, no reporting clause such as "..., säger Anna",
not a continuation starting with "Men" or "Därför", few names, no digits) and whose nouns,
verbs and participles are all in the SALDO dictionary. Coursebook sentences that begin
with an imperative are left out: they are the book talking to the student (*Skriv ...*). It also notes which grammar each
sentence shows.

**2. Plan.** Decides which words each unit teaches. A word is a candidate if it has a
level A1, A2 or B1, is not in `config/exclude.txt`, and the pool has sentences for it. The
level is the first CEFR level at which Swedish coursebooks use the word (Sen*Lex); for
about 450 common words that Sen*Lex does not list separately (*en, börja, köpa, efter*),
the Kelly list's level is used. Units are filled one word at a time, always taking the
word with the best score: how many sentences it makes usable right now, weighted up if it
is on a theme list of the unit's chapter, weighted by level, and held back if it belongs
to a later chapter's theme. A2 words start at unit 21, B1 at unit 46. A word on a unit's
`practise` list is taught in that unit at the latest. Words are tracked as `lemma/class`
(`hund/nn`, `äta/vb`; all function words are `/x`), so *hundarna* counts as `hund/nn` and
the noun *skola* is not the verb *skola* (*ska*). Names are free.

**3. Choose.** A sentence belongs to the first unit where all its words are known and all
its grammar is open. Each unit proposes 200 candidates in a fixed order:

1. sentences covering each new word (one for every word, then a second, up to five);
2. sentences showing what the unit opens or practises (40, shared between its points);
3. sentences on the chapter's theme, until 100 of the candidates are on theme;
4. the rest.

Within each of these, sentences on the chapter's theme come first, then sentences of the
preferred length, and the corpora alternate. A sentence is on theme when it contains a noun
from the chapter's theme lists. For 2 and 3, sentences that became usable in an earlier
unit and were never proposed may be used too; they contain only words the learner already
knows. No sentence is a candidate in two units.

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
- Verdicts are looked up by sentence id in all files of `verdicts/`, so the file a verdict
  sits in does not matter. A sentence that moves to another unit keeps its verdict.
- If a sentence has two verdicts, the first counts and `status.md` gives a warning.
- To overrule an accepted sentence yourself, add `{"id": "..."}` to `verdicts/human.jsonl`.

## The curriculum is in config/

**`outline.toml`**: 16 chapters of 5 units. Per unit:

- `focus`: the title. Only text.
- `opens`: grammar features allowed from that unit on. Moving a feature to another unit
  changes when that grammar may appear.
- `practise` (optional): grammar features or words (written as in the vocabulary,
  `"ligga/vb"`) that the unit's sentences must show. Nothing is held back for it.

**A unit's title is a promise, and the outline keeps it.** A title that names a topic comes
with `opens` or `practise` for grammar, or a `practise` list of words for a vocabulary
topic. A unit without either is titled "vocabulary". The
check is in `status.md`: the column *on topic* counts the final sentences that show what
the unit opens or practises, and a fully judged unit with fewer than 15 gets a warning.
The chapter titles name what the chapter's theme lists make its sentences about.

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

Features that are only practised and never restrict placement: `question` (the sentence is
a question), `pron3` (*den, det, de, dem* as pronouns), `advpos` (*inte, alltid* after the
verb of a main clause), `subadv` (the same adverbs before the verb of a subordinate
clause), `detadj` (*den stora bilen*), `advcmp` (comparative or superlative adverb), `attr`
(adjective directly before a noun), `reladv` (*där, dit* as relative adverbs), `compound`
(compound noun, see `is_compound` in `svenska/extract.py`), `partverb` (*tycka om, komma
ihåg*), `idiom` (other fixed expression).

- The corpora give no dictionary entry to some very common words (relative *som*, *många*,
  *varje*, *vilken*, the ordinals *första*, *tredje*). Function words, adjectives and
  ordinals without an entry are kept under their written form; a noun, verb or participle
  without an entry drops the sentence.
- A word is taught only if it has a level. A common word without one is silently never
  taught, and every sentence containing it is unusable: give it a level in `[extra_levels]`
  in the settings. Coursebooks list the letters of the alphabet as words, so one-letter
  words are left out, except *i* and *ö* (`ONE_LETTER_WORDS` in `svenska/plan.py`).
- A verb's conjugation comes from Sen*Lex; `[verb_class_override]` in the settings
  corrects it. Eleven very common irregular verbs (*vara, ha, komma, gå, få, göra, säga, se,
  bli, ta, skola*) are treated as first conjugation, so *var*, *hade* and *skulle* arrive
  at unit 22 and not at unit 44. About 60 regular verbs for which Sen*Lex gives no
  conjugation or a wrong one (*börja, köpa, tala*) are listed there too. A verb without any
  class waits for the unit that opens `v4`: when a new verb enters the plan, check it.
- Verbs that only exist with -s (*finnas, hoppas, trivas*) are ordinary verbs, not passives.

## The course interface

Open `docs/index.html` in a browser (double-click; no server needed). It reads `course.js`
in the same folder, which `finalize` rewrites every time. `docs/` is self-contained and is
served as a static site by GitHub Pages. Each view has its own address (`#unit=6`).

- **Outline.** Chapters and units, with the number of sentences and how many you have
  learnt. Units with a grammar note are printed bold, the others lighter.
- **Unit page.** Practice settings, a "Grammar" button for the unit's note, and two closed
  lists: the new words, and all sentences with translations. In the word list a noun is
  shown with *en* or *ett* (from Sen*Lex, else the Kelly list; about 20 mass nouns have
  none), a verb with *att*, an adjective with "adj.".
- **Practice.** Five kinds of exercise: type the Swedish, type the missing word, build the
  Swedish from tiles, type the English, build the English (off by default). An answer that
  is right except for å, ä, ö counts as correct and is shown in yellow, unless "Strict" is
  on. An empty answer shows the solution and counts as a miss. A missed sentence comes back
  at the end, up to twice. A sentence answered correctly at the first attempt counts as
  learnt, and the default order asks the others first. Results stay in the browser.
- **Sound.** The browser reads Swedish aloud with the device's own Swedish voice (speech
  synthesis; nothing is downloaded). With "Sound on", the button beside "Grammar" during
  practice, the Swedish is read after each answer and every Swedish sentence has a "Listen" button.
  "Sound off" silences both. The device decides how it sounds: if the Swedish is read with
  an English voice, set the system's speech language to Swedish (macOS: System Settings,
  Accessibility, Read & Speak, System speech language). The link "Sound not working?" on
  the outline page says the same. Without a Swedish voice the Sound button does not appear.
- **Flags.** "Flag sentence" marks a sentence you want out; "Download flags" gives lines to
  append to `verdicts/human.jsonl`.

## Reports

| File | Answers |
|---|---|
| `build/reports/plan.md` | Which words does each unit teach, and how many sentences does it have? |
| `build/vocabulary.tsv` | The same as a table, with level, theme mark and usual written forms |
| `build/reports/extract.md` | What is in the pool, and what was dropped? |
| `build/reports/status.md` | How far is each unit: candidates, judged, rejected, final, on topic, on theme; errors and warnings |

## Sources and credit

`CREDITS.md` has the full attribution, with links and licences. The interface shows the
same credits. If you add or change a source, update `CREDITS.md` and the credits section
in `docs/index.html` together. On the Kelly list, see `raw/README.md`.

| What | Source | Licence |
|---|---|---|
| Sentences | LäSBarT, 8 Sidor, COCTAILL and Bonnier novels I corpora, Språkbanken Text, University of Gothenburg | CC BY 4.0 |
| Word levels, inflection classes | Sen*Lex (Lindström Tiedemann, Alfter, Volodina), Språkbanken Text | CC BY 4.0 |
| Word levels, fallback | Swedish Kelly list (Volodina, Johansson Kokkinakis), Språkbanken Text | See `CREDITS.md` |
| Chapter themes and order of grammar (the chapter titles are ours) | Swedish Basic Course, Foreign Service Institute, U.S. Department of State, 1982 | Public domain |

English translations are made in step 4 with an AI model and are not part of the corpora.

## Known limits

- The corpus annotation is automatic. A small share of words is misanalysed, so a sentence
  can slip into a unit before its grammar is taught. The judge is told to reject these.
- 8 Sidor is a newspaper: many sentences are about events and people. COCTAILL is a corpus
  of coursebooks: some sentences are exercise material. The Bonnier novels are from
  1976-77: some sentences are dated, colloquially spelt or unsuitable. The judge is told to
  reject all of these.
- A chapter's theme shows in a good half of its sentences, not in all: every unit must also
  practise its 28 new words, and many of those are not theme words.
- Words above B1 are never taught, so about half of the pool is unused.
- A theme word waits for its chapter. *Kött* and *fisk* therefore come at unit 41 and
  *hund* at 39, although they are beginner words. Lower `later_theme_weight` towards 1.0 to loosen this.
- The course trains reading and writing. Speech is a synthetic voice, there are no
  dialogues, and greetings and other everyday phrases are rare in the sources.
- Only the judge checks naturalness and translation. Before relying on the course, have a
  Swedish speaker read a sample.
