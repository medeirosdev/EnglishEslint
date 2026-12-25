<p align="center">
  <img src="assets/logo.svg" alt="EnglishEslint Logo" width="132" height="132" />
</p>

<h1 align="center">EnglishEslint</h1>

<p align="center">
  <strong>ESLint for human-readable academic English — built for LaTeX, Markdown, research papers, and CLI coding agents.</strong>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.10+" />
  <img src="https://img.shields.io/badge/dependencies-zero-10B981?style=flat-square" alt="Zero Dependencies" />
  <img src="https://img.shields.io/badge/rules-34%20deterministic-6366F1?style=flat-square" alt="34 Rules" />
  <img src="https://img.shields.io/badge/formats-LaTeX%20%7C%20Markdown%20%7C%20Code-0EA5E9?style=flat-square" alt="Formats" />
  <img src="https://img.shields.io/badge/license-MIT-F59E0B?style=flat-square" alt="MIT License" />
</p>

---

## Why EnglishEslint?

LLMs write academic English in two exhausting ways:
1. **Synthetic AI slop:** *"In today's rapidly evolving landscape, this study delves into the intricate interplay..."*, bloated nominalizations (*"conduct an evaluation of"*), and endless `\item \textbf{Label:}` bullet lists.
2. **Hyper-compressed walls of prose:** 65-word sentences glued together with semicolons, nested parentheses, and 10 statistics stuffed into one breath.

Telling Claude or Gemini *"write like a human"* rarely sticks because prompts are soft suggestions. **EnglishEslint** turns clear academic writing into a **deterministic build check** with exact `file:line` diagnostics, separate `0–100` scores for AI patterns and clarity, and non-zero exit codes — so **Claude CLI**, **Antigravity CLI**, and human authors iterate until the prose is genuinely clear.

### Before vs. After (Bundled Examples)

| Document | Result | AI patterns / Clarity | What Happened |
| --- | :---: | :---: | --- |
| [`examples/ai_slop_paper.tex`](examples/ai_slop_paper.tex) | **FAIL** | **0 / 18** | Caught AI clichés (`AI001`), generic openings (`AI002`), bold-lead bullets (`LX001`), ungrounded claims (`LX003`), and hallucinated `\texttt{hyper\_quantum\_sync()}` (`CG001`). |
| [`examples/human_academic_paper.tex`](examples/human_academic_paper.tex) | **PASS** | **98 / 100** | 0 errors, varied natural rhythm, concrete numbers, and 4 real symbols verified against [`examples/sample_code/optimizer.py`](examples/sample_code/optimizer.py). |

### Sentences Made Easier to Read

Each sentence on the left is flagged by the rule shown. The rewrite on the right passes.

**Phrases that sound like AI**

| Before | After | Rule |
| --- | --- | --- |
| This study delves into the intricate interplay between sleep and memory. | This study examines how sleep affects memory. | `AI001` |
| In today's rapidly evolving landscape, online learning plays a pivotal role in education. | Many universities now teach some of their courses online. | `AI001`, `AI002` |
| Our findings shed light on soil recovery, paving the way for more sustainable farming. | Our findings show that soil recovers faster when fields rest for a year. | `AI007` |
| Not only does peer review save time, but it also improves drafts. | Peer review saves time and improves drafts. | `ST001` |

**Wordy sentences**

| Before | After | Rule |
| --- | --- | --- |
| It is worth noting that the sensor was utilized in order to measure humidity. | The sensor measured humidity. | `AI003`, `AI005` |
| Due to the fact that the sample was small, we did not compare age groups. | Because the sample was small, we did not compare age groups. | `AI003` |
| We conduct an evaluation of the two models. | We evaluate the two models. | `AI004` |

**Sentences that carry too much**

| Before | After | Rule |
| --- | --- | --- |
| Although the survey, which was sent to every student who had enrolled in the course during the first semester, received fewer answers than we had expected, the answers that we did receive were detailed enough to show why so many students had stopped attending the lectures. | We sent the survey to every student enrolled in the first semester. Fewer students answered than we expected. Even so, their answers explained why so many had stopped attending the lectures. | `RD001` |
| The model was trained on 1,200 images; the images came from three hospitals; two radiologists labeled them; disagreements went to a third. | We trained the model on 1,200 images from three hospitals. Two radiologists labeled each image, and a third settled any disagreement. | `RD006` |
| Accuracy rose from 71.2% to 84.5%, recall from 65.1% to 79.8%, precision from 70.4% to 82.3%, and F1 from 67.6% to 81.0%. | Accuracy rose from 71.2% to 84.5%. Recall, precision, and F1 improved by similar amounts (Table 2). | `RD008` |

The linter finds the problem and suggests a fix, but most of these rewrites need a person or an agent. `--fix` only makes safe replacements, such as *"due to the fact that"* → *"because"*. When a vague sentence needs a fact, as in the soil example, take it from your own results. The sentences and numbers above are invented.

For whole paragraphs, see the [before-and-after pairs in six fields](examples/fields/README.md), from medicine to history.

---

## Key Features

- **LaTeX-Aware Parser:** Strips preambles, comments, math, citations, tables, code, and conditionals, and reads captions and footnotes as separate text. Every issue keeps its **exact line and column**.
- **Multi-File Papers:** Follows `\input`, `\include`, `\subfile`, and `\import`, and reports each issue in the file where it occurs.
- **Safe Autofix (`--fix`):** Replaces wordy phrases only where meaning and grammar are preserved.
- **Made for Existing Papers:** Inline `disable` comments, baselines, and `--diff main` let you adopt the linter without fixing everything first.
- **Two Scores:** *AI patterns* and *Clarity* are graded separately, so a dense human paper is not mistaken for an AI one.
- **Limits From Real Papers:** Thresholds and AI phrases come from [measurements](benchmarks/RESULTS.md) on almost 500 human papers and more than 14,000 AI and human texts.
- **Cross-Reference Checks:** Finds undefined `\ref`s, figures nobody mentions, `\cite` keys missing from the `.bib`, and unexplained acronyms.
- **HTML Report:** A single file to share with a supervisor or co-author, with every issue marked in the text.
- **34 Deterministic Academic Rules:** Catches both classic LLM clichés and dense, unreadable academic prose (semicolon chaining, parenthetical overload, stat-dumping).
- **Code-to-Paper Grounding (`--code`):** Cross-checks `\texttt{...}` / `` `...` `` symbols against your real Python, JS/TS, C/C++, Java, Rust, or Go codebase to catch hallucinated function names.
- **Native CLI Agent Workflow (`englisheslint init`):** Scaffolds `.englisheslint.yml`, `CLAUDE.md`, `AGENTS.md`, skills for **Claude CLI** & **Antigravity CLI**, plus an optional Claude Code `PostToolUse` hook.
- **Academic Blueprints (`englisheslint blueprint`):** Human-first article guides and starter LaTeX templates (`imrad`, `ieee`, `lab-report`, `literature-review`, `thesis-chapter`).
- **Zero Runtime Dependencies:** Pure Python 3.10+ standard library.

---

## Installation

```bash
git clone https://github.com/medeirosdev/EnglishEslint.git
cd EnglishEslint

# Install globally with uv (recommended)
uv tool install --editable .

# Or with pip, without cloning
pip install git+https://github.com/medeirosdev/EnglishEslint.git
```

Both `englisheslint` and the short alias `eeslint` will be available in your terminal.

---

## Quick Start

### 1. Lint a LaTeX paper or university report

```bash
englisheslint check paper.tex
```

Add `--code` to verify code references and `--sections` for per-section readability metrics:

```bash
englisheslint check paper.tex --code ./src --sections
```

Try the bundled examples right away:

```bash
englisheslint check examples/ai_slop_paper.tex --code examples/sample_code
englisheslint check examples/human_academic_paper.tex --code examples/sample_code --sections
```

### 2. Wire into Claude CLI & Antigravity CLI

Inside any paper, thesis, or university report repository:

```bash
englisheslint init --profile academic-clear --claude-hook
```

This scaffolds:

| File | Purpose |
| --- | --- |
| `.englisheslint.yml` | Profile, score threshold, rule overrides, custom banlist |
| `CLAUDE.md` & `AGENTS.md` | The 10 Laws of Clear Academic Writing + mandatory lint loop |
| `.claude/skills/englisheslint/SKILL.md` | Dedicated writing skill for Claude CLI |
| `.agents/skills/englisheslint/SKILL.md` | Dedicated writing skill for Antigravity CLI |
| `.claude/settings.json` *(with `--claude-hook`)* | Lints every `.tex` file the agent edits and sends failures back to it |

### 3. Agent-Friendly Output (`--format agent`)

```bash
englisheslint check examples/ai_slop_paper.tex --code examples/sample_code --format agent
```

```text
RESULT: FAIL | FILE: examples/ai_slop_paper.tex | AI_PATTERNS: 0/100 (min 90) | CLARITY: 18/100 (min 80) | PROFILE: academic-clear
METRICS: words=345 sentences=21 avg_len=16.4 rhythm_std=7.5 fk_grade=15.0 errors=26 warnings=39 info=2
ISSUES:
- examples/ai_slop_paper.tex:12 [ERROR] [AI001] (Abstract) AI cliché: "delves into" | FIX: Prefer: examines or analyzes
- examples/ai_slop_paper.tex:12 [WARNING] [ST001] (Abstract) Formulaic AI contrast structure detected. | FIX: Overused AI 'Not only... (but) also...' framing. Rewrite as a direct statement or two short sentences.
- examples/ai_slop_paper.tex:21 [WARNING] [LX001] (Introduction) AI bold-lead bullet pattern (3/3 items in itemize start with bold labels). | FIX: Convert this bullet list into cohesive academic prose (keep bullets only for genuine enumerations).
- examples/ai_slop_paper.tex:23 [WARNING] [CG001] (Introduction) Code symbol "hyper_quantum_sync()" not found in provided --code files. | FIX: Verify the identifier name against your source code or add it to ignore_terms if external.
...
NEXT_ACTION: Fix all ERROR issues first, then reduce WARNINGs until AI_PATTERNS >= 90, CLARITY >= 80, and errors=0. Re-run `englisheslint check` to verify.
```

---

### 4. Fix the easy problems automatically

```bash
englisheslint check paper.tex --fix-dry-run   # show the changes as a diff
englisheslint check paper.tex --fix           # apply them, then lint again
```

`--fix` handles replacements such as *"due to the fact that"* → *"because"*, *utilize* → *use*, and *don't* → *do not*. It skips quotations and leaves anything that needs judgment to you.

### 5. Adopt it in a paper that already exists

Record today's issues once, then fail only on new ones:

```bash
englisheslint check paper/ --write-baseline .englisheslint-baseline.json
englisheslint check paper/ --baseline .englisheslint-baseline.json
```

Or check only the lines changed since a branch or commit:

```bash
englisheslint check paper/ --diff main
```

With either option, the scores count only the issues that are shown.

### 6. Share a readable report

```bash
englisheslint check paper.tex --format html -o report.html
```

The page shows the text without LaTeX markup, marks each issue, and works offline.

---

## The 34 Rules

Rules marked **AI** count toward the AI-pattern score. All others count toward the clarity score.

| Category | Rule IDs | What They Catch |
| --- | --- | --- |
| **AI Patterns (AI)** | `AI001`, `AI002`, `AI007`, `ST001`, `ST002`, `ST006`, `LX001`, `RD002` | AI clichés (*delve, tapestry, pivotal role*), generic openings, **stock phrases stacked close together**, formulaic contrasts, buzzword triads, robotic conclusions, `\item \textbf{Label:}` lists, uniform sentence rhythm. |
| **Word Choice** | `AI003`–`AI006`, `AC001`, `AC002` | Wordy fillers (*"It is worth noting that"*), zombie nouns (*"conduct an evaluation of"*), inflated words (*utilize, leverage, elucidate*), hype, contractions, acronyms never spelled out. |
| **Sentence Flow** | `ST003`–`ST005` | Em-dash overuse, stacked transitions (*Furthermore / Moreover*), passive voice clusters. |
| **Readability** | `RD001`, `RD003`–`RD008` | Long sentences, walls of text, reading grade, clause nesting, semicolon chaining, parenthetical overload, stat-dumping ("table-in-a-sentence"). |
| **LaTeX and References** | `LX002`–`LX007` | Bullet-dominated prose, vague claims without `\cite{}`, leaked Markdown, **undefined `\ref`**, **uncited figures and tables**, **`\cite` keys missing from the bibliography**. |
| **Section Discipline** | `SC001`–`SC002` | Abstract length and citations, Abstract–Conclusion echo. |
| **Project Terms** | `CB001` | Phrases from your own `custom_banlist`. |
| **Code Grounding** | `CG001` | Hallucinated function or class names in `\texttt{...}` and ungrounded Methodology sections when `--code` is provided. |

The reference checks need the whole document, so they are skipped for single chapters and when an `\input` file is missing.

Inspect any rule from the terminal:

```bash
englisheslint rules
englisheslint rules --category readability
englisheslint rules --id RD008
```

---

## Profiles & Configuration

| Profile | Best For | Sentence Limit | Max FK Grade | Minimum AI / Clarity |
| --- | --- | :---: | :---: | :---: |
| `academic-clear` *(default)* | Computing, engineering, and physics papers, theses | 32 words | 16.5 | 90 / 80 |
| `academic-journal` | Medicine, biology, and social science papers, where longer sentences are normal | 41 words | 18.5 | 90 / 80 |
| `academic-strict` | Text that an agent rewrites until it is very easy to read | 28 words, error over 40 | 15.5 | 90 / 85 |
| `academic-simple` | University essays, accessible ESL academic prose | 22 words | 12.5 | 90 / 85 |
| `report-tech` | Lab reports, engineering and code documentation | 26 words | 14.5 | 90 / 82 |

Contractions are allowed only in `report-tech`. The limits of `academic-clear` and `academic-journal` sit near the 90th percentile of human papers in those fields.

Customize per repository with `.englisheslint.yml`:

```yaml
profile: academic-clear
min_ai_score: 90
min_clarity_score: 80      # or min_score to set both
fail_on_errors: true

rules:
  AI002: warning
  RD004: warning
  LX004: off

custom_banlist:
  "magic black box": "unexplained model"

ignore_terms:
  - mitigate
```

A cliché that people also use, such as *paradigm shift*, is an `AI001` error only near other stock phrases. To make every `AI001` match an error, set `AI001: error`.

Misspelled settings, rule IDs, and severities are reported as errors with a suggested correction.

### Silencing a single line

Use comments for quotations and terms of art. Text after `--` is an optional reason.

```latex
% englisheslint-disable-next-line AI001 -- direct quotation
The minister called it ``a rich tapestry of cultures''.

Firms utilize spare capacity. % englisheslint-disable-line AI005

% englisheslint-disable RD001
...
% englisheslint-enable RD001
```

In Markdown, write `<!-- englisheslint-disable-next-line AI001 -->`. A comment without rule IDs applies to every rule. Place it at the line number shown in the report.

---

## How Reliable Is It?

We measured the rules on texts that were not used to adjust them:

| Text | Fails the AI-pattern gate |
| --- | ---: |
| 635 excerpts from published articles | 2% |
| The same articles continued by GPT-4o or GPT-4o mini | 100% |
| Continued by Gemma 2 or Llama 3 | 76–94% |
| Continued by Claude Haiku 4.5 | 80% |
| Continued by GPT-5 mini | 64% |
| 12 short texts by Claude Opus 5 | 2 of 12 |

- **Human papers pass.** Of 254 full papers written before 2022, 218 pass (86%): arXiv papers with `academic-clear`, and journal articles with `academic-journal`.
- **The newest models mostly pass too.** They avoid many of the listed phrases. The sample is small, but expect low detection for them.
- **Asking the AI to sound human did not help it.** Two small local models failed the gate in 55 of 60 texts, with or without that request. Larger models were not tested.

Treat a low AI-pattern score as a list of phrases to rewrite. It is **not proof of who wrote a text**, so do not use EnglishEslint to accuse anyone of using AI.

Tables, method, and limitations are in [benchmarks/RESULTS.md](benchmarks/RESULTS.md).

---

## CLI Reference

```bash
englisheslint check <paths...> [--profile P] [--code SRC] [--format text|agent|json|github|html] [-o FILE]
                    [--sections] [--stdin] [--min-score N | --min-ai-score N --min-clarity-score N]
                    [--fix | --fix-dry-run] [--baseline FILE | --write-baseline FILE] [--diff REF] [--no-follow]
englisheslint init [--dir .] [--profile P] [--claude-hook] [--force]
englisheslint rules [--category CAT] [--id RULE_ID]
englisheslint blueprint [imrad|ieee|lab-report|literature-review|thesis-chapter] [--latex] [-o FILE]
englisheslint profiles
englisheslint hook    # used by the Claude Code hook
```

Exit codes: `0` passed, `1` failed the quality gate, `2` usage or configuration error.

### GitHub Actions

```yaml
- uses: actions/checkout@v4
- uses: actions/setup-python@v5
  with:
    python-version: "3.12"
- run: pip install git+https://github.com/medeirosdev/EnglishEslint.git
- run: englisheslint check paper/main.tex --code src/ --format github
```

### pre-commit

```yaml
repos:
  - repo: https://github.com/medeirosdev/EnglishEslint
    rev: v0.3.0
    hooks:
      - id: englisheslint      # or englisheslint-fix
        files: ^paper/
```

---

## Development

```bash
pip install -e ".[dev]"
pytest
ruff check .
```

Releases are listed in the [changelog](CHANGELOG.md). Publishing a GitHub release runs the PyPI workflow in [`.github/workflows/publish.yml`](.github/workflows/publish.yml).

## License

MIT License — see [LICENSE](LICENSE).
