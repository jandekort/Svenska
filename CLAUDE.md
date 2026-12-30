# Rules for every session in this repository

Read `README.md` first. The project is small on purpose. Keep it that way.

1. `raw/` is never edited. `build/` is never edited by hand. Change `config/`, then run
   `python3 -m svenska course`.
2. Nothing is repaired. A doubtful sentence gets the verdict `reject` and is not used.
   Do not rewrite Swedish sentences, and do not add sentences of your own.
3. A verdict is written once per sentence and never changed by an agent. If a verdict
   looks wrong, tell the human; they can overrule it in `verdicts/human.jsonl`.
4. No loops. Judging a unit is one pass over its candidates. If a unit ends below its
   target, report it and stop; do not retry, and do not change settings to make it pass.
5. Exact questions are answered by the code, not by reading: which words a unit teaches,
   whether a sentence is allowed in a unit, counts. Run the command and read the report.
6. A course run never changes code or `config/`. Changing the pipeline or the curriculum
   is a separate task, done only when the human asks for it, and ends with
   `python3 -m unittest` and `python3 -m svenska course` both clean.
7. Add no dependency, no new step and no new file format without the human's agreement.

Commands

    python3 -m svenska course        # plan, choose, finalize: about 5 seconds
    python3 -m svenska todo 12       # the candidates of unit 12 without a verdict
    python3 -m svenska finalize      # after writing verdicts
    python3 -m unittest
