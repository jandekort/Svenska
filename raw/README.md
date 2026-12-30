# raw/ : source data, never edited

Put these four files here, with exactly these names. They are not part of the repository
archive because of their size. `python3 -m svenska verify` checks them against `SHA256SUMS`.

| File | What it is | Download | Licence |
|---|---|---|---|
| `lasbart.xml.bz2` | LäSBarT: easy-to-read Swedish and children's book text, 104,058 sentences | https://sprakbanken.se/en/resources/lasbart | CC BY 4.0 |
| `attasidor.xml.bz2` | 8 Sidor: easy-read news articles, 539,256 sentences | https://sprakbanken.se/en/resources/attasidor | CC BY 4.0 |
| `sen-lex.csv` | Sen*Lex: at which CEFR level Swedish coursebooks use each word; inflection classes | https://sprakbanken.se/en/resources (search "Sen*Lex") | CC BY 4.0 |
| `kelly.xml` | Swedish Kelly list: 8,425 frequent lemmas with a level 1-6. Fallback for word levels | https://sprakbanken.se/en/resources/kelly | See note |

**Licence of the Kelly list.** Its Språkbanken page is inconsistent: the download table says
CC BY 4.0, the description says "CC-BY-SA 3.0, LGPL 3.0". Only the level number of some
words is used from it. Clarify this before publishing a course built with it; to build
without it, replace the file by one containing only `<LexicalResource></LexicalResource>`
and update `SHA256SUMS` (about 450 common words then lose their level, among them
*en, börja, köpa, efter, mot*, so `[extra_levels]` in the settings would have to list them).

All four are published by Språkbanken Text, University of Gothenburg. Both corpora are
distributed with their sentences in scrambled order and with every word already analysed
(part of speech, inflection, SALDO lemma). Keep the `.bz2` files compressed.

If Språkbanken publishes a new version of a file, the checksum will differ. To adopt it
deliberately: replace the file, run `sha256sum lasbart.xml.bz2 attasidor.xml.bz2 sen-lex.csv kelly.xml > SHA256SUMS`
in this folder, then `python3 -m svenska all`, and commit the result as one change.
Sentence ids may differ between versions, which would orphan existing verdicts.
