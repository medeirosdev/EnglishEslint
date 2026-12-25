# Changelog

## 0.4.0

### Changed

- `AI007` knows 36 more stock phrases, taken from models of 2024 and 2025. It reports them when 3 different ones stand within 200 words. How many make an error depends on the length of the text.
- `AI001` clichés that people also use, such as "paradigm shift", are warnings when they stand alone. Setting `AI001: error` in the configuration restores the old behavior.
- `ST001` (formulaic contrasts) is a warning by default.
- "synergy" and "synergistic" moved from `AI001` to `AI007`, because they are technical terms in pharmacology.
- New configuration files no longer set the severity of `AI001`, `AI002`, and `ST001`.

### Added

- The `academic-journal` profile, for medicine, biology, and the social sciences.
- Example texts in six fields, before and after rewriting.
- Benchmarks on 484 more human papers, on 8 AI models of 2024 and 2025, and a robustness check.

### Fixed

- Author-date citations typed by hand, such as "(Smith, 2010; Lee, 2011)", no longer count as words, commas, semicolons, or parentheses of the sentence.

## 0.3.0

### Changed

- Two scores replace the single one: *AI patterns* and *Clarity*, each with its own minimum. `min_score` still works and sets both.
- Agent output shows `AI_PATTERNS:` and `CLARITY:` instead of `SCORE:`. JSON adds `scores` and drops `threshold`.
- Scores depend on the density of issues. Long papers used to score lower for the same quality.
- `academic-clear` uses limits measured on human papers, and long sentences are never errors in it. The previous limits are now the `academic-strict` profile.
- `LX001` (bold-lead bullets) is a warning by default. It ignores numbered pairs and description lists.
- Phrases that humans use as often as AI, such as "bridge the gap" and "cutting-edge", moved from `AI001` to `AI005`.
- `RD002` (uniform rhythm) counts toward the AI-pattern score.

### Added

- `AI007`: stock phrases that AI overuses, reported only when several occur close together.
- `LX005` undefined references, `LX006` uncited figures and tables, `LX007` citation keys missing from the bibliography, and `AC002` unexplained acronyms.
- `--format html` for a shareable report, and `-o` to write any format to a file.
- `--min-ai-score` and `--min-clarity-score`.
- Detection benchmarks on the RAID dataset and on local models.

## 0.2.0

### Fixed

- LaTeX lines that start with commands such as `\noindent` or `\label{...}` are no longer dropped.
- Commands, citations, and formulas can span several lines.
- Environment names, colors, and other command arguments no longer leak into the prose.
- `\citealp`, `\autocites`, Pandoc `[@key]`, and other citation styles count as citations.
- `init --claude-hook` refuses to touch a `.claude/settings.json` it cannot parse. It used to replace the file.
- The Claude Code hook now reaches the agent (exit code 2, output on stderr). Run `init --claude-hook` again to upgrade.
- Folders named `build`, `dist`, or `venv` above the checked path no longer hide every file.
- A document without prose fails with a warning. It used to score 100/100.
- Markdown front matter, HTML, and comments are not read as prose, and wrapped list items stay together.
- Files in Windows-1252 or Latin-1 can be read.
- A `.englisheslint.yml` inside the checked directory is found, and each file uses its nearest configuration.

### Added

- `\input`, `\include`, `\subfile`, and `\import` are followed. Issues point at the original file.
- Captions and footnotes are linted as separate text.
- `--fix` and `--fix-dry-run` for safe replacements.
- `englisheslint-disable` comments for LaTeX and Markdown.
- `--baseline`, `--write-baseline`, and `--diff REF` to report only new issues.
- Column numbers in terminal, JSON, and GitHub output.
- `CB001`: `custom_banlist` has its own rule and works when `AI001` is off.
- A false-positive benchmark on arXiv papers from 2018, in `benchmarks/`.
- pre-commit hooks, CI, and a PyPI release workflow.

### Changed

- An invalid configuration is an error (exit code 2) with a suggested correction. It used to be ignored.
- `init` no longer pins `min_score`, so each profile keeps its own threshold.
