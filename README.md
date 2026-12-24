# EnglishEslint

**A deterministic linter for clear, human-readable academic English in LaTeX, Markdown, and technical reports.**

AI assistants often produce academic English that sounds synthetic and exhausting to read: generic warm-up openings (*"In today's rapidly evolving landscape..."*), cliché vocabulary (*delve, tapestry, pivotal, leverage*), bloated nominalizations (*"conduct an evaluation of"*), monotonous sentence rhythm, and endless `\item \textbf{Label:}` bullet lists.

Asking an LLM to "write like a human" rarely works because prompts are soft guidance. **EnglishEslint** turns clear academic writing into a hard quality gate with exact `file:line` diagnostics, a 0–100 score, and non-zero exit codes — so **Claude CLI**, **Antigravity CLI**, and human authors can verify and fix prose just like code.

## Features

- **LaTeX-aware parser:** Strips math (`$...$`, `equation`, `align`), `\cite{}`, `\ref{}`, tables, figures, and code blocks while preserving exact `.tex` line numbers. Also supports Markdown and plain text.
- **28 deterministic academic rules** across 6 categories:
  - **Lexical (`AI001`–`AI006`, `AC001`):** AI clichés, generic throat-clearing openings, weak hedges, zombie nouns, inflated C2 words, promotional hype, and formal academic register.
  - **Structural (`ST001`–`ST006`):** Formulaic contrasts (*"It is not just X, it is Y"*), empty rule-of-three adjective padding, em-dash overuse, mechanical transition stacking, passive voice clusters, and robotic conclusions.
  - **Readability & Rhythm (`RD001`–`RD008`):** Long sentences, monotonous sentence length (low burstiness), paragraph walls of text, Flesch-Kincaid Grade ceiling, clause overload, semicolon chaining, parenthetical overload, and stat-dumping ("table-in-a-sentence").
  - **LaTeX Hygiene (`LX001`–`LX004`):** AI bold-lead bullet syndrome (`\item \textbf{Label:}`), bullet-dominated prose, vague literature claims without `\cite{}`, straight quotes, and leaked Markdown `**bold**`.
  - **Section Discipline (`SC001`–`SC002`):** Abstract length and citation rules, plus Abstract–Conclusion echo detection.
  - **Code Grounding (`CG001`):** Pass `--code ./src` to detect hallucinated function/class names in `\texttt{...}` and verify that Methodology sections reference real code.
- **Built-in Academic Profiles:** `academic-clear` (default), `academic-simple`, and `report-tech`.
- **Native CLI Agent Integration (`englisheslint init`):** Scaffolds `.englisheslint.yml`, `CLAUDE.md`, `AGENTS.md`, skills for Claude CLI and Antigravity CLI, and an optional Claude Code `PostToolUse` hook.
- **Academic Blueprints (`englisheslint blueprint`):** Ready-to-use writing guides and LaTeX starter templates (`imrad`, `ieee`, `lab-report`, `literature-review`, `thesis-chapter`).
- **Zero runtime dependencies:** Pure Python 3.10+ standard library.

## Installation

```bash
# Editable install from source
pip install -e .

# Or with uv
uv pip install -e .
```

After installation, both `englisheslint` and the short alias `eeslint` are available on your `PATH`.

## Quick Start

### 1. Lint a LaTeX paper or report

```bash
englisheslint check paper.tex
```

Include source code cross-checking and per-section readability stats:

```bash
englisheslint check paper.tex --code ./src --sections
```

Compare the bundled examples:

```bash
englisheslint check examples/ai_slop_paper.tex --code examples/sample_code
englisheslint check examples/human_academic_paper.tex --code examples/sample_code
```

### 2. Integrate with Claude CLI and Antigravity CLI

Run `init` inside your paper or thesis repository:

```bash
englisheslint init --profile academic-clear --claude-hook
```

This generates:
- `.englisheslint.yml` — project configuration and custom banlist.
- `CLAUDE.md` and `AGENTS.md` — the 10 Laws of Clear Academic Writing plus the mandatory `englisheslint check --format agent` loop.
- `.claude/skills/englisheslint/SKILL.md` and `.agents/skills/englisheslint/SKILL.md` — dedicated agent skills.
- `.claude/settings.json` (with `--claude-hook`) — runs `englisheslint check` automatically whenever Claude edits a `.tex` file.

### 3. Agent-friendly output format

```bash
englisheslint check paper.tex --format agent
```

```text
RESULT: FAIL | FILE: paper.tex | SCORE: 32/100 (min 85) | PROFILE: academic-clear
METRICS: words=312 sentences=18 avg_len=17.3 rhythm_std=6.4 fk_grade=15.8 errors=9 warnings=16 info=1
ISSUES:
- paper.tex:12 [ERROR] [AI002] (Abstract) Generic AI opening: "In today's rapidly evolving digital landscape" | FIX: Delete throat-clearing opener and start directly with the research problem.
- paper.tex:12 [ERROR] [AI001] (Abstract) AI cliché: "delves into" | FIX: Prefer: examines or analyzes
- paper.tex:25 [ERROR] [LX001] (Introduction) AI bold-lead bullet pattern (3/3 items in itemize start with bold labels). | FIX: Convert this bullet list into cohesive academic prose.
NEXT_ACTION: Fix all ERROR issues first, then reduce WARNINGs until SCORE >= 85 and errors=0. Re-run `englisheslint check` to verify.
```

## CLI Reference

| Command | Description |
| --- | --- |
| `englisheslint check <paths...>` | Lint `.tex`, `.md`, or `.txt` files or directories (`--profile`, `--code`, `--format text\|agent\|json\|github`, `--sections`, `--stdin`) |
| `englisheslint init` | Scaffold config, `CLAUDE.md`, `AGENTS.md`, agent skills, and optional `--claude-hook` |
| `englisheslint rules` | List all 28 rules (filter with `--category` or inspect one with `--id AI001`) |
| `englisheslint blueprint [name]` | Print writing guide or starter LaTeX skeleton (`--latex`, `-o main.tex`) |
| `englisheslint profiles` | Display built-in academic profiles and their thresholds |

## Profiles

| Profile | Best For | Target Sentence Len | Max FK Grade | Contractions |
| --- | --- | --- | --- | --- |
| `academic-clear` | Journal papers, IEEE/ACM, theses | <= 28 words | 15.5 | Forbidden |
| `academic-simple` | University essays, accessible ESL academic prose | <= 22 words | 12.5 | Forbidden |
| `report-tech` | Lab reports, engineering & code documentation | <= 26 words | 14.5 | Allowed |

## Configuration (`.englisheslint.yml`)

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

## Running Tests

```bash
pytest
```

## License

MIT License. See [LICENSE](LICENSE).
