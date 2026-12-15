# REKOA G6b0 — Public evidence corpus & retrieval exploration

This is an additive research-only package, not a change to the validated G5e4 application. 11 public source summaries in 14 passages, including four Casablanca historical incidents and official transport audit/investigation material. All texts are attributed French paraphrases, not original excerpts, raw incident logs or approved procedures. Local source hashes cover the paraphrases only. The MTA record API was inaccessible; the MTA entry is metadata only. No factual claim about internal PCM roles or repair procedures. No operational import, no model write access, no network at runtime. Public-source review and question construction were done together, so these 24 P-cases are exploratory; T01–T24 remain untouched. Six unanswerable questions are supplied for later answer-level adjudication; retrieving a related passage is not an answer, and this probe cannot certify abstention.

Run from package root with Python 3.12:

```
python tools/verify_package.py --manifest manifest.json
python tools/verify_gate6b0.py --out evidence/local/gate6b0.json
python tools/verify_gate6b0.py --model-dir C:\Models\rekoa-minilm-l12 --out evidence/local/gate6b0_hybrid.json
```

The last command is optional and requires the previously validated MiniLM installation and dependencies. It uses the actual existing embedding adapter and ranker, caches embeddings for this standalone exercise, and compares to BM25. It is not the full authenticated retrieval API, PostgreSQL path or A0–A3 benchmark. Timings exclude document embedding preparation, model loading is separately reported; no comparison to production latency is valid. No Qwen, Docker or browser required. No threshold is tuned or acceptance claim made; all results including misses are retained. The source data and visible exploratory oracle are outside all application corpus paths. G6b requires separately frozen cases, comparators, raw outputs and adjudication. Do not use these public findings to authorize any intervention.
