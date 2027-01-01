# raw/ : source data, never edited

Put these six files here, with exactly these names. They are not part of the repository
because of their size (one is larger than GitHub accepts). `python3 -m svenska verify`
checks them against `SHA256SUMS`.

## Sentence corpora

| File | What it is | Size | Download page |
|---|---|---|---|
| `lasbart.xml.bz2` | LäSBarT: easy-to-read Swedish and children's book text, 104,058 sentences | 17 MB | https://sprakbanken.se/en/resources/lasbart |
| `attasidor.xml.bz2` | 8 Sidor: easy-read news articles, 539,256 sentences | 171 MB | https://sprakbanken.se/en/resources/attasidor |
| `coctaill.xml.bz2` | COCTAILL: coursebooks for Swedish as a second language, 89,091 sentences | 17 MB | https://sprakbanken.se/en/resources/coctaill |
| `romi.xml.bz2` | Bonnier novels I: 69 novels from 1976-77, 462,625 sentences | 135 MB | https://sprakbanken.se/en/resources/romi |

On each page, take the file listed under "Download" whose name ends in `.xml.bz2`. Direct
links for the two newest additions:

- https://sprakbanken.se/nedladdningar/coctaill.xml.bz2
- https://sprakbanken.se/nedladdningar/romi.xml.bz2

All four are licensed CC BY 4.0.

## Word levels

| File | What it is | Download page | Licence |
|---|---|---|---|
| `sen-lex.csv` | Sen*Lex: at which CEFR level Swedish coursebooks use each word; inflection classes | https://sprakbanken.se/en/resources (search "Sen*Lex") | CC BY 4.0 |
| `kelly.xml` | Swedish Kelly list: 8,425 frequent lemmas with a level 1-6. Fallback for word levels | https://sprakbanken.se/en/resources/kelly | See note |

**Licence of the Kelly list.** Its Språkbanken page is inconsistent: the download table says
CC BY 4.0, the description says "CC-BY-SA 3.0, LGPL 3.0". Only the level number of some
words is used from it. Clarify this before publishing a course built with it; to build
without it, replace the file by one containing only `<LexicalResource></LexicalResource>`
and update `SHA256SUMS` (about 450 common words then lose their level, among them
*en, börja, köpa, efter, mot*, so `[extra_levels]` in the settings would have to list them).

## Notes

All six are published by Språkbanken Text, University of Gothenburg. The corpora are
distributed with their sentences in scrambled order and with every word already analysed
(part of speech, inflection, SALDO lemma). Keep the `.bz2` files compressed. A browser may
save a download under a slightly different name; rename it to the name in the table.

If Språkbanken publishes a new version of a file, the checksum will differ. To adopt it
deliberately: replace the file, run
`sha256sum lasbart.xml.bz2 attasidor.xml.bz2 sen-lex.csv kelly.xml coctaill.xml.bz2 romi.xml.bz2 > SHA256SUMS`
in this folder (on macOS: `shasum -a 256` in place of `sha256sum`), then
`python3 -m svenska all`, and commit the result as one change. Sentence ids may differ
between versions, which would orphan existing verdicts.

To add a corpus: put the file here, add it to `CORPORA` and `SOURCE` in
`svenska/common.py`, to `source_weight` in `config/settings.toml`, to `SHA256SUMS`, and to
the credits (`CREDITS.md` and the "Sources and licences" page in `docs/index.html`).
