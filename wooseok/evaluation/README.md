# Claim evaluation

The measured exploratory results and limits are in [REPORT.md](REPORT.md).

This directory contains a balanced 30-claim sample from the [official FEVER 2018 labelled development set](https://fever.ai/dataset/fever.html). FEVER is by James Thorne, Andreas Vlachos, Christos Christodoulopoulos and Arpit Mittal. Its [license terms](https://fever.ai/download/fever/license.html) apply to the copied claims and annotations. `build_sample.py` recreates the sample from the official JSONL with seed `20261205`, claim length 25–120 characters, and 10 claims per label. The FEVER IDs and annotated Wikipedia page titles are retained.

Run from `wooseok/` after configuring `OPENAI_API_KEY`, `OPENAI_MODEL`, and `TAVILY_API_KEY`:

```bash
/Users/mac/venvs/news/bin/python3 -m evaluation.cli --limit 3 --output evaluation/results/smoke.json
/Users/mac/venvs/news/bin/python3 -m evaluation.cli --limit 30 --output evaluation/results/full.json
```

The candidate experiment keeps production prompts unchanged and compares the same cases with more explicit query constraints and verdict guidance. It also asks Tavily for eight candidates instead of five (the evidence processor still selects five):

```bash
/Users/mac/venvs/news/bin/python3 -m evaluation.cli --limit 30 --prompt-dir evaluation/prompts/candidate --max-search-results 8 --output evaluation/results/candidate.json
/Users/mac/venvs/news/bin/python3 -m evaluation.compare evaluation/results/full.json evaluation/results/candidate.json
```

Use the paired report before changing production settings; a prompt or retrieval change is not an improvement merely because it was tried.

The Graph is evaluated at **claim level**, so this does not measure news collection or claim extraction. FEVER labels were assigned against a 2017 Wikipedia snapshot; today's open web may support or refute an item that FEVER marks `NOT ENOUGH INFO`. The sample is small, English, and not representative of Korean news.

Accuracy and Macro F1 use the fixed three classes. A failed claim has no prediction and counts against its gold class. Citation exactness checks that the emitted quote is a substring of the Graph's collected evidence and that ID, title, source and URL match. Gold page citation/retrieval rates compare Wikipedia article titles to FEVER annotations; other valid sources can score as non-matches. Retrieval matching uses the final search round returned by the Graph. These checks **do not prove that a quote logically supports a verdict**.

The report records elapsed time, observed Tavily search calls and LLM token usage when returned by the SDK. The USD figure is an indicative pay-as-you-go equivalent using [OpenAI's published GPT-5 mini standard rates](https://developers.openai.com/api/docs/models/gpt-5-mini) ($0.25 input, $2.00 output per million tokens) and [Tavily's published $0.008 per credit](https://www.tavily.com/pricing) with [one credit per basic search](https://docs.tavily.com/documentation/api-reference/endpoint/search). Cache discounts, monthly included credits, taxes, retries not captured by the tool wrapper, and other account terms are not reflected. For another model, the total USD estimate is omitted.
