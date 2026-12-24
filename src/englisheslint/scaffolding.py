"""Scaffolding (`englisheslint init`) for Claude CLI, Antigravity CLI, and project config."""

from __future__ import annotations

import json
from pathlib import Path

DEFAULT_CONFIG_YAML = """# EnglishEslint configuration
# Profiles: academic-clear | academic-simple | report-tech
profile: {profile}
min_score: 85
fail_on_errors: true

# Override individual rule severities: off | info | warning | error
rules:
  AI001: error
  AI002: error
  ST001: error
  LX001: error

# Project-specific banned phrases (optional)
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
2. **Ban AI clichés.** Never use *delve, tapestry, pivotal role, underscores the importance, serves as a testament, myriad, plethora, intricate interplay, harness the potential, paves the way, leverage, holistic, multifaceted, seamless*.
3. **Kill zombie nouns.** Prefer direct verbs (*evaluate, analyze, compare, improve, reduce*) over bloated phrases (*conduct an evaluation of, achieve an improvement in*).
4. **Use plain academic words.** Prefer *use* over *utilize*, *explain* over *elucidate*, *improve* over *ameliorate*, *begin* over *commence*, *main* over *predominant*.
5. **No formulaic AI contrasts or triads.** Avoid *"It is not just X, it is Y"*, *"Not only does X..., it also..."*, and empty 3-adjective praise (*"robust, scalable, and efficient"*).
6. **Write connected paragraphs, not bold-lead bullets.** Avoid `\\item \\textbf{Label:} ...` lists in academic prose.
7. **Control sentence length and rhythm.** Target <= 25 words per sentence on average, split sentences > 28 words, and mix short anchor sentences (8-12 words) with medium explanations (18-24 words).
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
- `SCORE >= 85` (or the threshold in `.englisheslint.yml`)

Fix every reported line directly rather than softening the config.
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
   - Re-run `englisheslint check` after edits until `RESULT: PASS` (`errors=0` and `SCORE >= target`).
   - Never disable rules to bypass failures unless the user explicitly asks to change `.englisheslint.yml`.
"""

CLAUDE_HOOK_COMMAND = (
    'python3 -c "import json,sys,subprocess,pathlib; '
    "d=json.load(sys.stdin); "
    "p=(d.get('tool_input') or {}).get('file_path',''); "
    "ext=pathlib.Path(p).suffix.lower(); "
    "sys.exit(0) if ext not in ('.tex','.ltx') else "
    "sys.exit(subprocess.call(['englisheslint','check',p,'--format','agent']))\""
)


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
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return "overwritten" if path.exists() and force else "created"


def _configure_claude_hook(project_dir: Path) -> str:
    settings_path = project_dir / ".claude" / "settings.json"
    settings_path.parent.mkdir(parents=True, exist_ok=True)

    data: dict = {}
    if settings_path.exists():
        try:
            data = json.loads(settings_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            data = {}

    hooks = data.setdefault("hooks", {})
    post_tool = hooks.setdefault("PostToolUse", [])

    # Check if already registered
    for entry in post_tool:
        for h in entry.get("hooks", []):
            if "englisheslint" in str(h.get("command", "")):
                return "skipped (hook already configured)"

    post_tool.append(
        {
            "matcher": "Edit|Write",
            "hooks": [
                {
                    "type": "command",
                    "command": CLAUDE_HOOK_COMMAND,
                }
            ],
        }
    )
    settings_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return "configured"


def scaffold_project(
    project_dir: Path,
    profile: str = "academic-clear",
    with_claude_hook: bool = False,
    force: bool = False,
) -> list[tuple[str, str]]:
    """Initialize EnglishEslint config + Claude CLI & Antigravity CLI instructions/skills."""
    results: list[tuple[str, str]] = []
    project_dir.mkdir(parents=True, exist_ok=True)

    cfg_path = project_dir / ".englisheslint.yml"
    status = _write_if_needed(cfg_path, DEFAULT_CONFIG_YAML.format(profile=profile), force=force)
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
        hook_status = _configure_claude_hook(project_dir)
        results.append((str(project_dir / ".claude" / "settings.json"), hook_status))

    return results
