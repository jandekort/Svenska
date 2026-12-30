# verdicts/

`uNN.jsonl`: the judge's verdicts, one JSON object per line, written once. A verdict belongs
to its sentence: all files are read together and looked up by sentence id, so a verdict
stays valid when the sentence moves to another unit. If a sentence was judged twice, the
first verdict counts (files in name order) and `finalize` reports it as a warning. Format in `svenska/finalize.py` and `.claude/agents/judge.md`.

`human.jsonl` (optional): sentences you reject yourself, one `{"id": "..."}` per line.
"Download flags" in the course interface (`docs/index.html`) produces lines in this format. They overrule the judge.
