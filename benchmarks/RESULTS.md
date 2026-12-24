# Benchmark results

These are the measurements for version 0.3.0. They answer three questions: do human papers pass, are AI texts caught, and where do the limits come from?

## Summary

- **Human papers:** 24 of 29 unseen papers pass the default `academic-clear` profile. In version 0.2.0, 1 of 29 passed.
- **Human abstracts:** 2% fail the AI-pattern gate.
- **AI abstracts:** 12% to 73% fail the gate, depending on the model.
- **Small local models:** 58% of texts fail the gate, even though half were asked to sound human.

The AI-pattern score finds phrases worth rewriting. It does not prove who wrote a text.

## Method

| Corpus | Contents | Use |
| --- | --- | --- |
| Human papers | The first 6 arXiv submissions of 2018 in each of 12 categories, version 1. 60 of 72 are usable: eleven have no LaTeX source and one has fewer than 1,000 words of prose. IDs are in [`human_corpus.json`](human_corpus.json). | Limits and false positives |
| [RAID](https://huggingface.co/datasets/liamdugan/raid) abstracts | About 600 per author: humans and 6 AI models, on the same titles. | Phrase list and detection |
| Local models | 60 introductions and conclusions from two small models. Texts are in [`local_generations.json`](local_generations.json). | Detection only |

Human papers and RAID abstracts are split into a *tune* and a *test* half. Rules and limits were adjusted on the tune half only. Parser bugs were fixed on both halves. The local texts were not used to adjust any rule.

"Fails the AI-pattern gate" means an AI-pattern score below 90 or an AI-pattern error.

## Detection on RAID abstracts (test half)

| Author | Abstracts | At least one AI pattern | Fails the AI-pattern gate |
| --- | ---: | ---: | ---: |
| human | 296 | 8% | 2% |
| chatgpt | 296 | 77% | 47% |
| gpt4 | 296 | 71% | 34% |
| llama-chat | 296 | 89% | 73% |
| mistral-chat | 295 | 67% | 43% |
| mpt-chat | 296 | 70% | 45% |
| cohere-chat | 293 | 45% | 12% |

Texts flagged per rule. A ratio above 1 means the rule fires more often on AI texts:

| Rule | Human | AI (mean of models) | Ratio |
| --- | ---: | ---: | ---: |
| `AI007` | 3.7% | 61.6% | 16.6 |
| `AI001` | 0.7% | 4.3% | 6.4 |
| `RD002` | 3.4% | 19.8% | 5.9 |
| `ST006` | 0.0% | 0.6% | 5.6 |
| `ST002` | 0.0% | 0.5% | 5.1 |
| `AI005` | 16.2% | 38.5% | 2.4 |
| `AI002` | 0.3% | 0.7% | 2.2 |
| `RD004` | 40.5% | 52.0% | 1.3 |
| `AC002` | 1.7% | 1.9% | 1.1 |
| `AI006` | 2.0% | 1.9% | 0.9 |
| `AI004` | 0.7% | 0.4% | 0.6 |
| `LX003` | 0.3% | 0.2% | 0.5 |
| `AI003` | 12.8% | 5.4% | 0.4 |
| `RD001` | 77.4% | 29.5% | 0.4 |
| `ST004` | 1.0% | 0.3% | 0.3 |
| `RD005` | 16.6% | 4.1% | 0.2 |
| `ST005` | 10.1% | 2.1% | 0.2 |
| `RD007` | 14.5% | 2.0% | 0.1 |
| `AC001` | 1.7% | 0.2% | 0.1 |
| `RD008` | 5.4% | 0.5% | 0.1 |
| `RD003` | 63.2% | 4.5% | 0.1 |
| `ST003` | 1.0% | 0.1% | 0.1 |
| `RD006` | 4.7% | 0.2% | 0.0 |

Long sentences, long paragraphs, and semicolons are more common in the human abstracts. That is why those rules count toward clarity and not toward the AI-pattern score.

## Detection on local models

Each model wrote the same 15 papers twice. The *plain* request only describes the task. The *sound human* request also asks the model to avoid AI clichés and to vary sentence length.

| Model | Request | Texts | At least one AI pattern | Fails the AI-pattern gate |
| --- | --- | ---: | ---: | ---: |
| llama3.2:3b | sound human | 15 | 93% | 87% |
| llama3.2:3b | plain | 15 | 73% | 27% |
| qwen2.5:3b | sound human | 15 | 93% | 60% |
| qwen2.5:3b | plain | 15 | 93% | 60% |

Texts flagged per rule: RD004 90%, AI007 83%, AI005 83%, RD001 48%, AI001 25%, RD002 20%, AI006 18%, LX002 12%, RD005 10%, ST003 8%, AI002 5%, ST006 5%.

Overall, 35 of 60 texts (58%) fail the gate. Asking for human-sounding text did not lower detection for these two small models. Larger models may follow that request better, and 15 texts per row is a small sample.

## Human papers (test half)

Papers: 29 of 36, 148,189 words

- Median scores: AI patterns 100, clarity 88
- Pass the AI-pattern gate: 27 of 29
- Reach the clarity minimum: 27 of 29
- Pass everything with academic-clear: 24 of 29
- Pass everything with academic-strict: 4 of 29

| Rule | Name | Score | Papers flagged | Issues per 1,000 words |
| --- | --- | --- | ---: | ---: |
| `RD001` | long-sentence | clarity | 100% | 6.10 |
| `AI003` | weak-academic-hedge | clarity | 93% | 0.72 |
| `RD005` | clause-overload | clarity | 90% | 1.22 |
| `RD003` | paragraph-wall-of-text | clarity | 86% | 1.06 |
| `RD007` | parenthetical-overload | clarity | 76% | 1.34 |
| `ST005` | passive-voice-cluster | clarity | 69% | 0.43 |
| `RD006` | semicolon-chaining | clarity | 66% | 0.47 |
| `AI005` | inflated-vocabulary | clarity | 66% | 0.36 |
| `RD008` | stat-dumping-in-prose | clarity | 52% | 0.23 |
| `RD004` | readability-ceiling | clarity | 45% | 0.27 |
| `ST004` | mechanical-transitions | clarity | 38% | 0.16 |
| `AI006` | empty-intensifiers-hype | clarity | 31% | 0.11 |
| `LX004` | latex-typography-hygiene | clarity | 28% | 0.20 |
| `RD002` | monotonous-sentence-rhythm | AI | 28% | 0.06 |
| `AC002` | undefined-acronym | clarity | 24% | 0.07 |
| `AC001` | academic-register | clarity | 21% | 0.14 |
| `SC001` | abstract-discipline | clarity | 21% | 0.05 |
| `LX006` | uncited-float | clarity | 17% | 0.09 |
| `SC002` | abstract-conclusion-echo | clarity | 14% | 0.03 |
| `LX002` | excessive-bullet-lists | clarity | 10% | 0.03 |
| `ST003` | em-dash-overuse | clarity | 10% | 0.03 |
| `LX005` | undefined-reference | clarity | 7% | 0.02 |
| `LX001` | ai-bold-lead-bullets | AI | 7% | 0.01 |
| `AI007` | stacked-ai-phrasing | AI | 3% | 0.01 |
| `AI001` | ai-cliche-vocabulary | AI | 3% | 0.01 |
| `AI002` | generic-ai-opening | AI | 3% | 0.01 |
| `AI004` | zombie-nouns | clarity | 3% | 0.01 |
| `LX003` | ungrounded-literature-claim | clarity | 0% | 0.00 |
| `LX007` | missing-bib-entry | clarity | 0% | 0.00 |
| `ST001` | formulaic-ai-contrast | AI | 0% | 0.00 |
| `ST002` | empty-rule-of-three | AI | 0% | 0.00 |
| `ST006` | formulaic-ai-conclusion | AI | 0% | 0.00 |

## Human papers (tune half)

Papers: 31 of 36, 247,538 words

- Median scores: AI patterns 100, clarity 89
- Pass the AI-pattern gate: 26 of 31
- Reach the clarity minimum: 28 of 31
- Pass everything with academic-clear: 23 of 31
- Pass everything with academic-strict: 0 of 31

| Rule | Name | Score | Papers flagged | Issues per 1,000 words |
| --- | --- | --- | ---: | ---: |
| `RD001` | long-sentence | clarity | 100% | 5.32 |
| `RD005` | clause-overload | clarity | 100% | 0.80 |
| `RD007` | parenthetical-overload | clarity | 94% | 1.12 |
| `RD003` | paragraph-wall-of-text | clarity | 87% | 0.86 |
| `AI003` | weak-academic-hedge | clarity | 84% | 0.64 |
| `ST005` | passive-voice-cluster | clarity | 74% | 0.43 |
| `AI005` | inflated-vocabulary | clarity | 71% | 0.53 |
| `RD004` | readability-ceiling | clarity | 61% | 0.18 |
| `RD006` | semicolon-chaining | clarity | 58% | 0.36 |
| `RD008` | stat-dumping-in-prose | clarity | 52% | 0.24 |
| `ST004` | mechanical-transitions | clarity | 48% | 0.17 |
| `AC001` | academic-register | clarity | 45% | 0.59 |
| `AI006` | empty-intensifiers-hype | clarity | 35% | 0.11 |
| `AC002` | undefined-acronym | clarity | 35% | 0.08 |
| `LX002` | excessive-bullet-lists | clarity | 32% | 0.07 |
| `RD002` | monotonous-sentence-rhythm | AI | 29% | 0.04 |
| `LX004` | latex-typography-hygiene | clarity | 26% | 0.12 |
| `LX006` | uncited-float | clarity | 26% | 0.08 |
| `AI007` | stacked-ai-phrasing | AI | 19% | 0.06 |
| `AI004` | zombie-nouns | clarity | 19% | 0.03 |
| `LX001` | ai-bold-lead-bullets | AI | 19% | 0.02 |
| `SC002` | abstract-conclusion-echo | clarity | 16% | 0.02 |
| `ST003` | em-dash-overuse | clarity | 13% | 0.17 |
| `SC001` | abstract-discipline | clarity | 13% | 0.02 |
| `AI001` | ai-cliche-vocabulary | AI | 6% | 0.01 |
| `ST001` | formulaic-ai-contrast | AI | 6% | 0.01 |
| `LX007` | missing-bib-entry | clarity | 3% | 0.01 |
| `AI002` | generic-ai-opening | AI | 3% | 0.00 |
| `LX003` | ungrounded-literature-claim | clarity | 0% | 0.00 |
| `LX005` | undefined-reference | clarity | 0% | 0.00 |
| `ST002` | empty-rule-of-three | AI | 0% | 0.00 |
| `ST006` | formulaic-ai-conclusion | AI | 0% | 0.00 |

## Where the limits come from

Percentiles of the human papers in the tune half. Each value is the median across papers, so long papers do not dominate:

| Measure | p10 | p50 | p90 | p95 | p98 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Words per sentence | 9 | 18 | 32 | 37 | 44 |
| Commas per sentence | 0 | 1 | 2 | 3 | 4 |
| Words per paragraph | 12 | 53 | 137 | 163 | 199 |
| Sentences per paragraph | 1 | 3 | 6 | 8 | 10 |
| Flesch-Kincaid grade per section | 10.2 | 12.5 | 15.7 | 16.7 | 17 |
| Sentence length deviation per section | 5.79 | 8.72 | 11.6 | 13.2 | 13.5 |

`academic-clear` sets its limits near or above the 90th percentile, for example 32 words per sentence and 165 words per paragraph. `academic-strict` keeps the limits of version 0.2.0, which are stricter than most published papers.

## Limitations

- **Old models.** RAID covers models from 2022 and 2023. Newer models use other phrases, so expect lower detection.
- **Short texts.** RAID has abstracts, not full papers. Full AI-written papers were not measured.
- **Small paper sample.** With about 30 papers per half, one paper moves a percentage by 3 points.
- **One field mix and one year.** The human papers are all from January 2018, before LLM writing tools were common.
- **Not measured.** `CB001` and `CG001` need project configuration or source code.

## Reproduce

```bash
python benchmarks/false_positives.py download        # about 10 minutes
python benchmarks/false_positives.py measure --split test
python benchmarks/false_positives.py percentiles --split tune
python benchmarks/raid.py download
python benchmarks/raid.py detect --split test
python benchmarks/raid.py local
```

`generate_local.py` creates new local texts with [Ollama](https://ollama.com).
