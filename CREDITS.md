# Credits and licences

This course is built from the following works. The same information is shown to learners
under "Sources and licences" in `docs/index.html`. Keep both in step.

## Sentences

**LäSBarT: easy-to-read Swedish and children's book text**
Språkbanken Text (2017). LäSBarT (updated: 2017-03-30). [Data set]. Språkbanken Text,
University of Gothenburg. https://doi.org/10.23695/t30b-mt09
Resource page: https://sprakbanken.se/en/resources/lasbart
Licence: Creative Commons Attribution 4.0 International (CC BY 4.0),
https://creativecommons.org/licenses/by/4.0/

**8 Sidor: news articles from the easy-read newspaper 8 Sidor**
Språkbanken Text. 8 Sidor [Data set, version of 2025-12-05]. Språkbanken Text,
University of Gothenburg. Resource page: https://sprakbanken.se/en/resources/attasidor
The articles were written and published by the newspaper 8 Sidor, https://8sidor.se
Licence: CC BY 4.0, https://creativecommons.org/licenses/by/4.0/

**COCTAILL: coursebooks for Swedish as a second language**
Volodina, Elena, and Pilán, Ildikó (2014). COCTAILL [Data set]. Enriched and distributed
by Språkbanken. https://doi.org/10.23695/v8xs-p564
Resource page: https://sprakbanken.se/en/resources/coctaill
Reference: Volodina, E., Pilán, I., Rødven-Eide, S. and Heidarsson, H. (2014). You get what
you annotate: a pedagogically annotated corpus of coursebooks for Swedish as a Second
Language. NEALT Proceedings Series 22, 128-144.
Licence: CC BY 4.0, https://creativecommons.org/licenses/by/4.0/

**Bonnier novels I (1976-77): 69 novels published by Bonniers**
Språkbanken (2017). Bonnier novels I (1976-77) (updated: 2017-10-04). [Data set]. Enriched
and distributed by Språkbanken. https://doi.org/10.23695/xgmh-y377
Resource page: https://sprakbanken.se/en/resources/romi
Licence: CC BY 4.0, https://creativecommons.org/licenses/by/4.0/

**Changes made.** Individual sentences were selected from these corpora and are shown out
of their original context; nothing in their wording was changed. The English translations
are not part of the corpora: they were produced for this course with an AI model and are
not endorsed by the corpus publishers or the original authors. Every sentence in
`build/units/` and in the interface carries its corpus and its sentence id in that corpus.

## Word levels

**Sen*Lex**, part of the Swedish L2 profiles
Therese Lindström Tiedemann, David Alfter and Elena Volodina. Sen*Lex [Data set, 2023].
Språkbanken Text, University of Gothenburg. https://spraakbanken.gu.se/en/node/4746
Reference: Lindström Tiedemann, T., Alfter, D. and Volodina, E. A Practical Guide to the
Swedish L2 Lexical Profile. Huminfra Handbook.
Licence: CC BY 4.0. Used to decide at which point of the course a word is taught, and for
verb conjugation classes.

**Swedish Kelly list**
Elena Volodina and Sofie Johansson Kokkinakis. Swedish Kelly-list. Språkbanken Text,
University of Gothenburg. https://sprakbanken.se/en/resources/kelly
Licence: the resource page states CC BY 4.0 in its download table and "CC-BY-SA 3.0,
LGPL 3.0" in its description. Used only as a fallback for the level of about 450 words.
No part of the list is reproduced in the course.

## Outline

**Swedish Basic Course**
Ingrid Beach, Anne-Marie Carnemark, Margareta Feller and Margareta Weyl, with the editorial
assistance of Allen I. Weinstein. Foreign Service Institute, U.S. Department of State, 1982.
A work of the United States government, in the public domain. The chapter themes and the
order in which grammar is introduced follow this course; none of its text is used.

## Analysis

The corpora were annotated by Språkbanken Text with the Sparv pipeline, using the SALDO
lexicon. This project reads those annotations.
