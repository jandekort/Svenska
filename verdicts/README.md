# verdicts/

`uNN.jsonl`: the judge's verdict for each candidate sentence of unit NN, one JSON object
per line, written once. Format in `svenska/finalize.py` and `.claude/agents/judge.md`.

`human.jsonl` (optional): sentences you reject yourself, one `{"id": "..."}` per line.
The trial app's "Download flags" produces lines in this format. They overrule the judge.
