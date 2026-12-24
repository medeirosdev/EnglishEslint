# False positives on human papers

How often does each rule fire on papers written before LLM writing tools existed? This page answers that for version 0.2.0 with the default `academic-clear` profile.

## Method

- **Corpus:** the first 6 arXiv submissions of 2018 in each of 12 categories, always version 1. The IDs are in [`human_corpus.json`](human_corpus.json).
- **Exclusions:** 12 of the 72 papers. Eleven have no LaTeX source and one has fewer than 1,000 words of prose.
- **Split:** papers alternate between a *tune* and a *test* half. Rules were adjusted by looking only at the tune half. Parser bugs were fixed on both halves.
- **Not measured:** how many AI-written papers the rules catch, and `CB001` and `CG001`, which need project configuration or source code.

The samples are small. With about 30 papers per half, one paper moves a percentage by 3 points.

## Test half

Papers: 29 of 36 | Words: 148,189 | Median score: 63 | Pass: 1

| Rule | Name | Severity | Papers flagged | Issues per 1,000 words |
| --- | --- | --- | ---: | ---: |
| `RD001` | long-sentence | warning | 100% | 9.46 |
| `RD005` | clause-overload | info | 97% | 2.36 |
| `RD003` | paragraph-wall-of-text | warning | 93% | 1.30 |
| `AI003` | weak-academic-hedge | warning | 93% | 0.72 |
| `RD007` | parenthetical-overload | warning | 76% | 1.34 |
| `RD006` | semicolon-chaining | warning | 69% | 0.52 |
| `ST005` | passive-voice-cluster | warning | 69% | 0.43 |
| `AI005` | inflated-vocabulary | warning | 66% | 0.34 |
| `RD004` | readability-ceiling | warning | 59% | 0.40 |
| `RD008` | stat-dumping-in-prose | warning | 52% | 0.23 |
| `SC001` | abstract-discipline | warning | 48% | 0.11 |
| `ST004` | mechanical-transitions | warning | 38% | 0.16 |
| `AI006` | empty-intensifiers-hype | warning | 31% | 0.11 |
| `LX004` | latex-typography-hygiene | info | 28% | 0.20 |
| `RD002` | monotonous-sentence-rhythm | warning | 28% | 0.06 |
| `AC001` | academic-register | warning | 21% | 0.14 |
| `SC002` | abstract-conclusion-echo | warning | 14% | 0.03 |
| `LX002` | excessive-bullet-lists | warning | 10% | 0.03 |
| `ST003` | em-dash-overuse | warning | 10% | 0.03 |
| `AI001` | ai-cliche-vocabulary | error | 7% | 0.03 |
| `LX001` | ai-bold-lead-bullets | error | 7% | 0.01 |
| `AI002` | generic-ai-opening | error | 3% | 0.01 |
| `AI004` | zombie-nouns | warning | 3% | 0.01 |
| `LX003` | ungrounded-literature-claim | warning | 0% | 0.00 |
| `ST001` | formulaic-ai-contrast | error | 0% | 0.00 |
| `ST002` | empty-rule-of-three | warning | 0% | 0.00 |
| `ST006` | formulaic-ai-conclusion | warning | 0% | 0.00 |

## Tune half

Papers: 31 of 36 | Words: 247,538 | Median score: 65 | Pass: 0

| Rule | Name | Severity | Papers flagged | Issues per 1,000 words |
| --- | --- | --- | ---: | ---: |
| `RD001` | long-sentence | warning | 100% | 8.52 |
| `RD005` | clause-overload | info | 100% | 1.66 |
| `RD003` | paragraph-wall-of-text | warning | 97% | 1.08 |
| `RD007` | parenthetical-overload | warning | 94% | 1.12 |
| `AI003` | weak-academic-hedge | warning | 84% | 0.64 |
| `ST005` | passive-voice-cluster | warning | 74% | 0.43 |
| `AI005` | inflated-vocabulary | warning | 71% | 0.51 |
| `RD004` | readability-ceiling | warning | 68% | 0.32 |
| `RD006` | semicolon-chaining | warning | 58% | 0.47 |
| `RD008` | stat-dumping-in-prose | warning | 52% | 0.24 |
| `ST004` | mechanical-transitions | warning | 48% | 0.17 |
| `AC001` | academic-register | warning | 45% | 0.59 |
| `AI006` | empty-intensifiers-hype | warning | 35% | 0.11 |
| `LX002` | excessive-bullet-lists | warning | 32% | 0.07 |
| `RD002` | monotonous-sentence-rhythm | warning | 29% | 0.04 |
| `LX004` | latex-typography-hygiene | info | 26% | 0.12 |
| `AI004` | zombie-nouns | warning | 19% | 0.03 |
| `LX001` | ai-bold-lead-bullets | error | 19% | 0.02 |
| `AI001` | ai-cliche-vocabulary | error | 16% | 0.03 |
| `SC001` | abstract-discipline | warning | 16% | 0.03 |
| `SC002` | abstract-conclusion-echo | warning | 16% | 0.02 |
| `ST003` | em-dash-overuse | warning | 13% | 0.17 |
| `ST001` | formulaic-ai-contrast | error | 6% | 0.01 |
| `AI002` | generic-ai-opening | error | 3% | 0.00 |
| `LX003` | ungrounded-literature-claim | warning | 0% | 0.00 |
| `ST002` | empty-rule-of-three | warning | 0% | 0.00 |
| `ST006` | formulaic-ai-conclusion | warning | 0% | 0.00 |

## Reproduce

```bash
python benchmarks/false_positives.py download                      # about 10 minutes
python benchmarks/false_positives.py measure --split test
python benchmarks/false_positives.py measure --split tune --examples AI005
```
