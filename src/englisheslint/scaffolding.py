"""Scaffolding (`englisheslint init`) for Claude CLI, Antigravity CLI, and project config."""

from __future__ import annotations

import json
from pathlib import Path

from englisheslint.config import PROFILES

DEFAULT_CONFIG_YAML = """# EnglishEslint configuration
# Profiles: academic-clear | academic-journal | academic-strict | academic-simple | report-tech
profile: {profile}

# Every profile setting can be overridden (see `englisheslint profiles`)
# min_ai_score: {min_ai_score}
# min_clarity_score: {min_clarity_score}
# fail_on_errors: true

# Override individual rule severities: off | info | warning | error
rules:
  # AI001: error   # also for clichés that people use, such as "paradigm shift"

# Project-specific banned phrases, reported as CB001 (optional)
custom_banlist:
  # "state-of-the-art paradigm": "recent method"

# Domain terms to ignore in lexical or code-grounding checks (optional)
ignore_terms:
  # - mitigate
"""

AGENT_RULES_CONTENT = """<!-- ENGLISHESLINT:START -->
## Academic English Quality Gate (EnglishEslint)

All academic prose (`.tex`, `.md`, reports, papers) in this repository must read like clear, natural, human-written academic English — never synthetic AI prose.

### The 10 Laws of Clear Academic Writing
1. **Lead with the problem (No throat-clearing).** Never open with *"In today's rapidly evolving landscape..."* or *"In recent years, X has emerged as..."*.
2. **Ban AI clichés.** Never use *delve, tapestry, pivotal role, underscores the importance, serves as a testament, myriad, plethora, intricate interplay, harness the potential, holistic, multifaceted, seamless*. Do not stack stock phrases such as *novel approach, valuable insights, important implications, utilizes, leverages*.
3. **Kill zombie nouns.** Prefer direct verbs (*evaluate, analyze, compare, improve, reduce*) over bloated phrases (*conduct an evaluation of, achieve an improvement in*).
4. **Use plain academic words.** Prefer *use* over *utilize*, *explain* over *elucidate*, *improve* over *ameliorate*, *begin* over *commence*, *main* over *predominant*.
5. **No formulaic AI contrasts or triads.** Avoid *"It is not just X, it is Y"*, *"Not only does X..., it also..."*, and empty 3-adjective praise (*"robust, scalable, and efficient"*).
6. **Write connected paragraphs, not bold-lead bullets.** Avoid `\\item \\textbf{Label:} ...` lists in academic prose.
7. **Control sentence length and rhythm.** Average at most 25 words per sentence, split sentences over 32 words, and mix short anchor sentences (8-12 words) with medium explanations (18-24 words).
8. **Ground claims in evidence and code.** Never write *"Recent studies show..."* without `\\cite{...}`. When explaining an implementation, reference real function/class names from the codebase.
9. **Cut empty signposts and hype.** Delete *"It is worth noting that"*, *"It is important to highlight that"*, and promotional adverbs (*dramatically, seamlessly, revolutionary, groundbreaking*).
10. **Keep Conclusions distinct from Abstracts.** Synthesize implications, limitations, and concrete next steps instead of paraphrasing the Abstract.

### Mandatory Verification Loop
After creating or editing ANY `.tex` or `.md` paper/report file, you MUST run:
```bash
englisheslint check <file> --format agent
```
(Add `--code <src_dir>` when the paper describes code in this repository.)

Do **not** consider the writing task complete until:
- `RESULT: PASS`
- `errors=0`
- `AI_PATTERNS` and `CLARITY` both reach the minimum shown in the output

Fix every reported line directly rather than softening the config or adding `englisheslint-disable` comments.
<!-- ENGLISHESLINT:END -->
"""

SKILL_MD_CONTENT = """---
name: englisheslint
description: Enforce clear, human-readable academic English on LaTeX papers, university reports, and technical articles using the EnglishEslint CLI quality gate.
---

# EnglishEslint Academic Writing Skill

Use this skill whenever writing, editing, or reviewing academic papers (`.tex`), university reports, theses, or technical articles in English.

## Workflow

1. **Plan structure first (before prose):**
   - If starting a new document or section, inspect a blueprint with `englisheslint blueprint imrad` (or `ieee`, `lab-report`, `literature-review`, `thesis-chapter`).
   - Gather concrete facts, numbers, citations, and real code symbols (`--code`) before drafting prose.

2. **Draft with human academic discipline:**
   - Start with the concrete problem — zero warm-up clichés.
   - One claim per paragraph; short, clear sentences with varied rhythm (mix 8-12 word sentences with 18-24 word sentences).
   - Direct active verbs instead of nominalizations (*analyze* instead of *conduct an analysis of*).
   - Connected paragraphs instead of `\\item \\textbf{Label:} ...` bullet lists.
   - Cite every literature claim with `\\cite{...}` and quantify results instead of using hype words.

3. **Run the deterministic quality gate:**
   ```bash
   englisheslint check <path/to/paper.tex> --format agent
   ```
   When source code exists in the repo, include `--code`:
   ```bash
   englisheslint check <path/to/paper.tex> --code ./src --format agent
   ```

4. **Iterate until PASS:**
   - Fix every `[ERROR]` first, then address `[WARNING]` items line by line.
   - Re-run `englisheslint check` after edits until `RESULT: PASS` (`errors=0` and both scores at their minimum).
   - `englisheslint check <file> --fix` applies the safe word-level replacements for you.
   - Never disable rules, add `englisheslint-disable` comments, or write a baseline to bypass failures unless the user explicitly asks to change `.englisheslint.yml`.
"""

CLAUDE_HOOK_COMMAND = "englisheslint hook"


class ScaffoldError(Exception):
    """An existing project file could not be updated safely."""


def _upsert_marked_section(path: Path, section_text: str, force: bool = False) -> str:
    start_marker = "<!-- ENGLISHESLINT:START -->"
    end_marker = "<!-- ENGLISHESLINT:END -->"

    if path.exists():
        existing = path.read_text(encoding="utf-8")
        if start_marker in existing and end_marker in existing:
            if not force:
                return "skipped (already configured)"
            before = existing.split(start_marker, 1)[0]
            after = existing.split(end_marker, 1)[1]
            updated = before.rstrip() + ("\n\n" if before.strip() else "") + section_text.strip() + "\n" + after.lstrip()
            path.write_text(updated, encoding="utf-8")
            return "updated"
        updated = existing.rstrip() + "\n\n" + section_text.strip() + "\n"
        path.write_text(updated, encoding="utf-8")
        return "appended"

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("# Project Writing Instructions\n\n" + section_text.strip() + "\n", encoding="utf-8")
    return "created"


def _write_if_needed(path: Path, content: str, force: bool = False) -> str:
    if path.exists() and not force:
        return "skipped (exists)"
    status = "overwritten" if path.exists() else "created"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return status


def _load_claude_settings(path: Path) -> dict:
    """Read .claude/settings.json, refusing to continue if its contents would be lost."""
    if not path.exists():
        return {}
    problem = ""
    data = None
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig").strip() or "{}")
    except ValueError as exc:
        problem = f"it is not valid JSON ({exc})"
    else:
        hooks = data.get("hooks", {}) if isinstance(data, dict) else None
        post_tool = hooks.get("PostToolUse", []) if isinstance(hooks, dict) else None
        if not isinstance(post_tool, list) or not all(isinstance(e, dict) for e in post_tool):
            problem = "its structure is not what Claude Code expects"
    if problem:
        raise ScaffoldError(f"Cannot add the hook to {path}: {problem}. Fix the file and run init again.")
    return data


def _configure_claude_hook(settings_path: Path, data: dict) -> str:
    post_tool = data.setdefault("hooks", {}).setdefault("PostToolUse", [])
    status = "configured"
    for entry in post_tool:
        for hook in entry.get("hooks", []):
            command = str(hook.get("command", ""))
            if "englisheslint" not in command:
                continue
            # Version 0.1 installed an inline script whose output never reached the agent.
            if "subprocess.call(['englisheslint'" not in command:
                return "skipped (hook already configured)"
            hook["command"] = CLAUDE_HOOK_COMMAND
            status = "updated"
    if status == "configured":
        post_tool.append(
            {"matcher": "Edit|Write", "hooks": [{"type": "command", "command": CLAUDE_HOOK_COMMAND}]}
        )
    settings_path.parent.mkdir(parents=True, exist_ok=True)
    settings_path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return status


def scaffold_project(
    project_dir: Path,
    profile: str = "academic-clear",
    with_claude_hook: bool = False,
    force: bool = False,
) -> list[tuple[str, str]]:
    """Initialize EnglishEslint config + Claude CLI & Antigravity CLI instructions/skills."""
    results: list[tuple[str, str]] = []
    settings_path = project_dir / ".claude" / "settings.json"
    # Checked first so that a failure leaves the project untouched
    settings = _load_claude_settings(settings_path) if with_claude_hook else {}
    project_dir.mkdir(parents=True, exist_ok=True)

    cfg_path = project_dir / ".englisheslint.yml"
    status = _write_if_needed(cfg_path, DEFAULT_CONFIG_YAML.format(profile=profile, **{k: PROFILES[profile][k] for k in ("min_ai_score", "min_clarity_score")}), force=force)
    results.append((str(cfg_path), status))

    claude_md = project_dir / "CLAUDE.md"
    results.append((str(claude_md), _upsert_marked_section(claude_md, AGENT_RULES_CONTENT, force=force)))

    agents_md = project_dir / "AGENTS.md"
    results.append((str(agents_md), _upsert_marked_section(agents_md, AGENT_RULES_CONTENT, force=force)))

    claude_skill = project_dir / ".claude" / "skills" / "englisheslint" / "SKILL.md"
    results.append((str(claude_skill), _write_if_needed(claude_skill, SKILL_MD_CONTENT, force=force)))

    agy_skill = project_dir / ".agents" / "skills" / "englisheslint" / "SKILL.md"
    results.append((str(agy_skill), _write_if_needed(agy_skill, SKILL_MD_CONTENT, force=force)))

    if with_claude_hook:
        results.append((str(settings_path), _configure_claude_hook(settings_path, settings)))

    return results
