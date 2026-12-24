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
  <img src="https://img.shields.io/badge/rules-29%20deterministic-6366F1?style=flat-square" alt="29 Rules" />
  <img src="https://img.shields.io/badge/formats-LaTeX%20%7C%20Markdown%20%7C%20Code-0EA5E9?style=flat-square" alt="Formats" />
  <img src="https://img.shields.io/badge/license-MIT-F59E0B?style=flat-square" alt="MIT License" />
</p>

---

## Why EnglishEslint?

LLMs write academic English in two exhausting ways:
1. **Synthetic AI slop:** *"In today's rapidly evolving landscape, this study delves into the intricate interplay..."*, bloated nominalizations (*"conduct an evaluation of"*), and endless `\item \textbf{Label:}` bullet lists.
2. **Hyper-compressed walls of prose:** 65-word sentences glued together with semicolons, nested parentheses, and 10 statistics stuffed into one breath.

Telling Claude or Gemini *"write like a human"* rarely sticks because prompts are soft suggestions. **EnglishEslint** turns clear academic writing into a **deterministic build check** with exact `file:line` diagnostics, a `0–100` score, and non-zero exit codes — so **Claude CLI**, **Antigravity CLI**, and human authors iterate until the prose is genuinely clear.

### Before vs. After (Bundled Examples)

| Document | Result | Score | What Happened |
| --- | :---: | :---: | --- |
| [`examples/ai_slop_paper.tex`](examples/ai_slop_paper.tex) | **FAIL** | **0 / 100** | Caught AI clichés (`AI001`), generic openings (`AI002`), bold-lead bullets (`LX001`), ungrounded claims (`LX003`), and hallucinated `\texttt{hyper\_quantum\_sync()}` (`CG001`). |
| [`examples/human_academic_paper.tex`](examples/human_academic_paper.tex) | **PASS** | **98 / 100** | 0 errors, varied natural rhythm, concrete numbers, and 4 real symbols verified against [`examples/sample_code/optimizer.py`](examples/sample_code/optimizer.py). |

---

## Key Features

- **LaTeX-Aware Parser:** Strips preambles, comments, math, citations, tables, code, and conditionals, and reads captions and footnotes as separate text. Every issue keeps its **exact line and column**.
- **Multi-File Papers:** Follows `\input`, `\include`, `\subfile`, and `\import`, and reports each issue in the file where it occurs.
- **Safe Autofix (`--fix`):** Replaces wordy phrases only where meaning and grammar are preserved.
- **Made for Existing Papers:** Inline `disable` comments, baselines, and `--diff main` let you adopt the linter without fixing everything first.
- **29 Deterministic Academic Rules:** Catches both classic LLM clichés and dense, unreadable academic prose (semicolon chaining, parenthetical overload, stat-dumping).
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
RESULT: FAIL | FILE: examples/ai_slop_paper.tex | SCORE: 0/100 (min 85) | PROFILE: academic-clear
METRICS: words=345 sentences=21 avg_len=16.4 rhythm_std=7.5 fk_grade=15.0 errors=20 warnings=35 info=3
ISSUES:
- examples/ai_slop_paper.tex:12 [ERROR] [AI001] (Abstract) AI cliché: "delves into" | FIX: Prefer: examines or analyzes
- examples/ai_slop_paper.tex:12 [ERROR] [ST001] (Abstract) Formulaic AI contrast structure detected. | FIX: Overused AI 'Not only... (but) also...' framing. Rewrite as a direct statement or two short sentences.
- examples/ai_slop_paper.tex:21 [ERROR] [LX001] (Introduction) AI bold-lead bullet pattern (3/3 items in itemize start with bold labels). | FIX: Convert this bullet list into cohesive academic prose.
- examples/ai_slop_paper.tex:23 [WARNING] [CG001] (Introduction) Code symbol "hyper_quantum_sync()" not found in provided --code files. | FIX: Verify the identifier name against your source code or add it to ignore_terms if external.
NEXT_ACTION: Fix all ERROR issues first, then reduce WARNINGs until SCORE >= 85 and errors=0. Re-run `englisheslint check` to verify.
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

With either option, the score counts only the issues that are shown.

---

## The 29 Rules

| Category | Rule IDs | What They Catch |
| --- | --- | --- |
| **Lexical & AI Slop** | `AI001`–`AI006`, `AC001` | AI clichés (*delve, tapestry, pivotal role*), generic warm-up openings, weak hedges (*"It is worth noting that"*), zombie nouns (*"conduct an evaluation of"*), inflated C2 words (*utilize, leverage, elucidate*), marketing hype, informal contractions. |
| **Structural Patterns** | `ST001`–`ST006` | Formulaic contrasts (*"It is not just X, it is Y"*), empty rule-of-three buzzword lists, em-dash overuse, stacked transitions (*Furthermore / Moreover*), passive voice clusters, robotic AI conclusions. |
| **Readability & Rhythm** | `RD001`–`RD008` | Long sentences, monotonous sentence rhythm (low burstiness), paragraph walls of text, Flesch-Kincaid Grade ceiling, clause nesting, **semicolon chaining**, **parenthetical overload**, **stat-dumping** ("table-in-a-sentence"). |
| **LaTeX Hygiene** | `LX001`–`LX004` | `\item \textbf{Label:}` AI bullet syndrome, bullet-dominated prose, vague literature claims without `\cite{}`, straight quotes and leaked Markdown `**bold**` in `.tex`. |
| **Section Discipline** | `SC001`–`SC002` | Abstract word limits and no-citation rule; Abstract–Conclusion echo detection. |
| **Project Terms** | `CB001` | Phrases from your own `custom_banlist`. |
| **Code Grounding** | `CG001` | Hallucinated function/class names in `\texttt{...}` and ungrounded Methodology sections when `--code` is provided. |

Inspect any rule from the terminal:

```bash
englisheslint rules
englisheslint rules --category readability
englisheslint rules --id RD008
```

---

## Profiles & Configuration

| Profile | Best For | Target Sentence Len | Max FK Grade | Contractions |
| --- | --- | :---: | :---: | :---: |
| `academic-clear` *(default)* | Journal papers, IEEE/ACM, theses | `<= 28 words` | `15.5` | Forbidden |
| `academic-simple` | University essays, accessible ESL academic prose | `<= 22 words` | `12.5` | Forbidden |
| `report-tech` | Lab reports, engineering & code documentation | `<= 26 words` | `14.5` | Allowed |

Customize per repository with `.englisheslint.yml`:

```yaml
profile: academic-clear
min_score: 85
fail_on_errors: true

rules:
  AI001: error
  RD004: warning
  LX004: off

custom_banlist:
  "magic black box": "unexplained model"

ignore_terms:
  - mitigate
```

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

## False Positives

We ran the default profile on arXiv papers from January 2018, before LLM writing tools existed. These are the results on 29 papers that were not used to adjust the rules:

| Rules | Human papers flagged |
| --- | ---: |
| AI contrasts, buzzword triads, AI conclusions (`ST001`, `ST002`, `ST006`) | 0% |
| Generic openings (`AI002`) | 3% |
| AI clichés and bold-lead bullets (`AI001`, `LX001`) | 7% each |
| Inflated words (`AI005`) | 66% |
| Wordy fillers (`AI003`) | 93% |
| Long sentences (`RD001`) | 100% |

The two kinds of rules mean different things:

- **AI-pattern rules** rarely fire on human prose.
- **Clarity rules** fire on most published papers, because they set a stricter standard than journals do. Only 1 of the 29 papers passed the default gate, and the median score was 63.

A low score therefore means "hard to read", not "written by AI". Do not use EnglishEslint to accuse anyone of using AI. For an existing paper, start with `--baseline` or `--diff`.

The sample is small, and we have not measured how many AI-written papers the rules catch. See the [full table and method](benchmarks/RESULTS.md).

---

## CLI Reference

```bash
englisheslint check <paths...> [--profile P] [--code SRC] [--format text|agent|json|github] [--sections] [--stdin]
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
    rev: v0.2.0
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
