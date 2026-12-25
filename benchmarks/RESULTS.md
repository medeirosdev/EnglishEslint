# Benchmark results

These are the measurements for version 0.4.0. They answer three questions: do human papers pass, are AI texts caught, and where do the limits come from?

## Summary

- **Human papers:** 218 of 254 unseen papers pass (86%), and 239 of 254 pass the AI gate (94%).
- **AI text from 2024–2025 models:** 64% to 100% of the texts fail the AI gate, depending on the model. For human text from the same articles, it is 2%.
- **AI abstracts from 2022–2023 models:** 23% to 83% fail. For human abstracts, it is 3%.
- **The newest models mostly pass.** Only 2 of 12 texts by Claude Opus 5 fail, and none of 8 by Qwen 3.8.

The AI-pattern score finds phrases worth rewriting. It does not prove who wrote a text.

"Fails the AI gate" means an AI-pattern score below 90 or an AI-pattern error.

## Method

| Corpus | Contents | Use |
| --- | --- | --- |
| arXiv papers | 380 LaTeX papers, version 1: the first submissions of 2018 in 12 categories, and 22 random papers per year from 2008 to 2021, balanced over subject areas. 324 are usable. IDs are in [`human_corpus.json`](human_corpus.json). | Limits and false positives |
| Journal articles | 176 open-access articles from Europe PMC, 2010–2021, in 15 topics from medicine to history. 169 are usable. IDs are in [`pmc_corpus.json`](pmc_corpus.json). | Limits and false positives |
| [HAP-E-2](https://huggingface.co/datasets/browndw/human-ai-parallel-corpus-2) | About 500 words from each of 1,227 published articles, and what 8 AI models wrote instead of them | Phrase list and detection |
| [RAID](https://huggingface.co/datasets/liamdugan/raid) | About 600 abstracts per author: humans and 6 AI models, on the same titles | Phrase list and detection |
| [TextSight](https://huggingface.co/datasets/textsightai/ai-text-detection-benchmark-2026) | 56 texts by models of 2025–2026, and 183 passages by authors from non-English-speaking countries | Detection only |
| Local models | 60 introductions and conclusions from two small models, in [`local_generations.json`](local_generations.json) | Detection only |

A paper is usable when it has LaTeX or XML source and at least 1,000 words of English prose.

The first four corpora are split into a *tune* and a *test* half. Rules and limits were adjusted on the tune half only, and every table below that does not say otherwise shows the test half. The last two were not used to adjust any rule. The 29 test papers from 2018 and the RAID test half were also measured for version 0.3.0.

## Detection: models of 2024–2025 (HAP-E-2)

| Author | Texts | At least one AI pattern | Fails the AI gate | Failed in 0.3.0 |
| --- | ---: | ---: | ---: | ---: |
| human | 635 | 7% | 2% | 3% |
| claude-haiku-4.5 | 635 | 89% | 80% | 45% |
| gpt-5-mini | 635 | 80% | 64% | 19% |
| gpt-4o | 635 | 100% | 100% | 93% |
| gpt-4o-mini | 635 | 100% | 100% | 96% |
| gemma-2-27b | 635 | 97% | 94% | 68% |
| gemma-2-9b | 635 | 97% | 94% | 69% |
| llama-3-70b | 635 | 96% | 89% | 53% |
| llama-3-8b | 635 | 88% | 76% | 46% |
| Rule | Human | AI (mean of models) | Ratio | Ratio |

## Detection: abstracts by models of 2022–2023 (RAID)

| Author | Texts | At least one AI pattern | Fails the AI gate | Failed in 0.3.0 |
| --- | ---: | ---: | ---: | ---: |
| human | 296 | 7% | 3% | 2% |
| chatgpt | 296 | 72% | 64% | 47% |
| gpt4 | 296 | 67% | 51% | 34% |
| llama-chat | 296 | 86% | 83% | 73% |
| mistral-chat | 295 | 63% | 56% | 43% |
| mpt-chat | 296 | 56% | 55% | 45% |
| cohere-chat | 293 | 38% | 23% | 12% |
| Rule | Human | AI (mean of models) | Ratio | Ratio |

## Detection: models of 2025–2026 (TextSight)

| Author | Texts | At least one AI pattern | Fails the AI gate | Failed in 0.3.0 |
| --- | ---: | ---: | ---: | ---: |
| human | 183 | 1% | 1% | 1% |
| claude-opus-5 | 12 | 25% | 17% | 8% |
| gpt-4.1 | 12 | 33% | 25% | 25% |
| gpt-oss-120b | 12 | 25% | 25% | 25% |
| claude-haiku-4-5 | 12 | 33% | 33% | 8% |
| qwen-3.8-27b | 8 | 0% | 0% | 0% |
| Rule | Human | AI (mean of models) | Ratio | Ratio |

These texts have 200 to 300 words, and there are only 8 to 12 per model, so the percentages are rough. They still show the limit of a phrase list: the newest models avoid most of the phrases on it.

## Detection: small local models

Each model wrote the same 15 papers twice. The *plain* request only describes the task. The *sound human* request also asks the model to avoid AI clichés and to vary sentence length.

| Model | Request | Texts | At least one AI pattern | Fails the AI gate |
| --- | --- | ---: | ---: | ---: |
| llama3.2:3b | sound human | 15 | 100% | 93% |
| llama3.2:3b | plain | 15 | 80% | 80% |
| qwen2.5:3b | sound human | 15 | 100% | 93% |
| qwen2.5:3b | plain | 15 | 100% | 100% |

In version 0.3.0, 35 of these 60 texts failed. Now 55 do.

## Which rules separate AI from human text

Share of HAP-E-2 texts flagged per rule. A ratio above 1 means the rule fires more often on AI texts:

| Rule | Human | AI (mean of models) | Ratio |
| --- | ---: | ---: | ---: |
| `ST003` | 0.0% | 7.8% | 78.1 |
| `AI001` | 1.3% | 46.5% | 36.9 |
| `RD002` | 0.0% | 1.8% | 17.9 |
| `AI007` | 5.8% | 92.6% | 15.9 |
| `ST002` | 0.2% | 1.1% | 7.1 |
| `ST001` | 0.0% | 0.6% | 5.9 |
| `AI006` | 4.3% | 17.5% | 4.1 |
| `AI005` | 29.8% | 72.1% | 2.4 |
| `LX003` | 0.8% | 1.5% | 1.9 |
| `ST004` | 6.9% | 11.6% | 1.7 |
| `ST006` | 0.0% | 0.2% | 1.6 |
| `RD004` | 58.3% | 78.6% | 1.3 |
| `RD003` | 100.0% | 100.0% | 1.0 |
| `AI002` | 0.0% | 0.1% | 1.0 |
| `AC001` | 1.6% | 1.4% | 0.9 |
| `RD001` | 99.1% | 81.0% | 0.8 |
| `AC002` | 32.3% | 25.8% | 0.8 |
| `RD005` | 38.4% | 30.0% | 0.8 |
| `RD006` | 19.8% | 5.9% | 0.3 |
| `AI004` | 1.3% | 0.4% | 0.3 |
| `ST005` | 28.0% | 6.8% | 0.2 |
| `AI003` | 21.6% | 4.3% | 0.2 |
| `RD007` | 28.7% | 4.3% | 0.1 |
| `RD008` | 16.9% | 1.0% | 0.1 |

`RD003` fires on every text because the corpus has no paragraph breaks. The human texts in it have no em-dashes, so the `ST003` ratio is too high.

## Human papers

| Papers (test half) | Profile | Pass everything | Pass the AI gate | Reach the clarity minimum | Passed in 0.3.0 with `academic-clear` |
| --- | --- | ---: | ---: | ---: | ---: |
| arXiv | `academic-clear` | 148 of 169 | 163 of 169 | 158 of 169 | 137 of 169 |
| Journal articles | `academic-journal` | 70 of 85 | 76 of 85 | 78 of 85 | 34 of 85 |
| Journal articles | `academic-clear` | 47 of 85 | 76 of 85 | 52 of 85 | 34 of 85 |

`academic-strict` passes 11 of 169 arXiv papers and none of the journal articles. It is meant for text that will be rewritten until it passes.

### Rules on arXiv papers

| Rule | Name | Score | Papers flagged | Issues per 1,000 words |
| --- | --- | --- | ---: | ---: |
| `RD001` | long-sentence | clarity | 100% | 5.74 |
| `RD003` | paragraph-wall-of-text | clarity | 88% | 1.00 |
| `RD005` | clause-overload | clarity | 84% | 0.99 |
| `AI003` | weak-academic-hedge | clarity | 83% | 0.71 |
| `RD007` | parenthetical-overload | clarity | 80% | 1.19 |
| `ST005` | passive-voice-cluster | clarity | 74% | 0.42 |
| `RD006` | semicolon-chaining | clarity | 56% | 0.33 |
| `AI005` | inflated-vocabulary | clarity | 53% | 0.26 |
| `RD004` | readability-ceiling | clarity | 44% | 0.19 |
| `ST004` | mechanical-transitions | clarity | 40% | 0.13 |
| `RD008` | stat-dumping-in-prose | clarity | 35% | 0.19 |
| `AC002` | undefined-acronym | clarity | 34% | 0.13 |
| `LX004` | latex-typography-hygiene | clarity | 31% | 0.19 |
| `AI006` | empty-intensifiers-hype | clarity | 22% | 0.08 |
| `SC002` | abstract-conclusion-echo | clarity | 20% | 0.03 |
| `AC001` | academic-register | clarity | 18% | 0.08 |
| `SC001` | abstract-discipline | clarity | 18% | 0.04 |
| `LX006` | uncited-float | clarity | 16% | 0.08 |
| `AI004` | zombie-nouns | clarity | 15% | 0.04 |
| `RD002` | monotonous-sentence-rhythm | AI | 14% | 0.03 |
| `ST003` | em-dash-overuse | clarity | 12% | 0.07 |
| `LX002` | excessive-bullet-lists | clarity | 10% | 0.02 |
| `AI001` | ai-cliche-vocabulary | AI | 9% | 0.03 |
| `AI007` | stacked-ai-phrasing | AI | 7% | 0.05 |
| `LX001` | ai-bold-lead-bullets | AI | 5% | 0.01 |
| `LX005` | undefined-reference | clarity | 2% | 0.09 |
| `LX007` | missing-bib-entry | clarity | 2% | 0.01 |
| `LX003` | ungrounded-literature-claim | clarity | 2% | 0.00 |
| `ST001` | formulaic-ai-contrast | AI | 1% | 0.00 |
| `AI002` | generic-ai-opening | AI | 1% | 0.00 |
| `ST002` | empty-rule-of-three | AI | 0% | 0.00 |
| `ST006` | formulaic-ai-conclusion | AI | 0% | 0.00 |

### Rules on journal articles, with `academic-journal`

The articles are converted from XML to Markdown, so the `LX004`–`LX007` rules for LaTeX do not apply.

| Rule | Name | Score | Papers flagged | Issues per 1,000 words |
| --- | --- | --- | ---: | ---: |
| `RD001` | long-sentence | clarity | 100% | 3.63 |
| `RD005` | clause-overload | clarity | 100% | 2.01 |
| `RD007` | parenthetical-overload | clarity | 89% | 1.34 |
| `RD003` | paragraph-wall-of-text | clarity | 86% | 0.87 |
| `AI005` | inflated-vocabulary | clarity | 86% | 0.79 |
| `ST005` | passive-voice-cluster | clarity | 82% | 0.84 |
| `RD006` | semicolon-chaining | clarity | 82% | 0.72 |
| `RD008` | stat-dumping-in-prose | clarity | 73% | 0.90 |
| `AI003` | weak-academic-hedge | clarity | 71% | 0.51 |
| `RD004` | readability-ceiling | clarity | 47% | 0.26 |
| `AI007` | stacked-ai-phrasing | AI | 41% | 0.47 |
| `ST004` | mechanical-transitions | clarity | 38% | 0.17 |
| `AC002` | undefined-acronym | clarity | 35% | 0.18 |
| `AI006` | empty-intensifiers-hype | clarity | 32% | 0.12 |
| `AC001` | academic-register | clarity | 21% | 0.18 |
| `AI001` | ai-cliche-vocabulary | AI | 20% | 0.05 |
| `RD002` | monotonous-sentence-rhythm | AI | 20% | 0.05 |
| `SC001` | abstract-discipline | clarity | 20% | 0.04 |
| `SC002` | abstract-conclusion-echo | clarity | 19% | 0.04 |
| `LX002` | excessive-bullet-lists | clarity | 13% | 0.05 |
| `LX003` | ungrounded-literature-claim | clarity | 13% | 0.04 |
| `AI004` | zombie-nouns | clarity | 13% | 0.03 |
| `ST003` | em-dash-overuse | clarity | 5% | 0.03 |
| `ST001` | formulaic-ai-contrast | AI | 4% | 0.01 |
| `AI002` | generic-ai-opening | AI | 1% | 0.00 |
| `ST002` | empty-rule-of-three | AI | 1% | 0.00 |
| `LX001` | ai-bold-lead-bullets | AI | 0% | 0.00 |
| `LX004` | latex-typography-hygiene | clarity | 0% | 0.00 |
| `LX005` | undefined-reference | clarity | 0% | 0.00 |
| `LX006` | uncited-float | clarity | 0% | 0.00 |
| `LX007` | missing-bib-entry | clarity | 0% | 0.00 |
| `ST006` | formulaic-ai-conclusion | AI | 0% | 0.00 |

## Where the limits come from

Percentiles of the human papers in the tune half. Each value is the median across papers, so long papers do not dominate.

arXiv papers, the basis of `academic-clear`:

| Measure | p10 | p50 | p90 | p95 | p98 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Words per sentence | 8 | 18 | 33 | 38 | 44 |
| Commas per sentence | 0 | 1 | 2 | 3 | 4 |
| Words per paragraph | 11 | 50 | 130 | 161 | 192 |
| Sentences per paragraph | 1 | 3 | 6 | 7 | 9 |
| Flesch-Kincaid grade per section | 9.95 | 12.6 | 15.7 | 16.2 | 16.4 |
| Sentence length deviation per section | 6.16 | 8.96 | 11.7 | 13 | 13.2 |

Journal articles, the basis of `academic-journal`:

| Measure | p10 | p50 | p90 | p95 | p98 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Words per sentence | 12 | 24 | 41 | 46.5 | 54.5 |
| Commas per sentence | 0 | 1 | 3 | 4 | 6 |
| Words per paragraph | 39.5 | 113 | 208 | 256 | 288 |
| Sentences per paragraph | 2 | 4 | 8 | 10 | 11 |
| Flesch-Kincaid grade per section | 12.7 | 15.6 | 18.1 | 18.9 | 19.1 |
| Sentence length deviation per section | 6.79 | 10.1 | 14 | 15.9 | 15.9 |

Both profiles set their limits near the 90th percentile of their corpus. `academic-strict` keeps the limits of version 0.2.0.

### How many stock phrases make an error

`AI007` counts the different stock phrases within 200 words. A longer text has more chances to reach a number by accident, so the number grows with the length: 3 phrases below 300 words, 4 below 1,500, and 5 in a full paper. In the first experiment on the tune half, 5 phrases appeared in 0.7% of the human excerpts and in 50% to 99% of the AI ones.

## Robustness

`robustness.py` runs the linter on 2,349 documents with 4.7 million words, including every LaTeX and Markdown file above. It checks for crashes, repeatable results, exact positions, and automatic fixes that leave nothing to fix. It finds no problems.

## Limitations

- **The newest models.** Detection falls sharply for them, and the sample is small.
- **Continuations, not whole papers.** HAP-E-2 has excerpts of about 500 words. Full AI-written papers were not measured.
- **Edited text.** AI text that a person revised was not measured.
- **Fields.** Biology, medicine, and the social sciences come from open-access journals only.
- **Not measured.** `CB001` and `CG001` need project configuration or source code.

## Reproduce

```bash
python benchmarks/false_positives.py download        # about 40 minutes
python benchmarks/pmc.py download                    # about 7 minutes
pip install pyarrow                                  # only to read HAP-E-2
python benchmarks/detection.py download --dataset hape2
python benchmarks/detection.py download --dataset raid
python benchmarks/detection.py download --dataset textsight

python benchmarks/false_positives.py measure --split test
python benchmarks/pmc.py measure --split test
python benchmarks/detection.py detect --dataset hape2 --split test
python benchmarks/detection.py local
python benchmarks/robustness.py
```

`generate_local.py` creates new local texts with [Ollama](https://ollama.com).
