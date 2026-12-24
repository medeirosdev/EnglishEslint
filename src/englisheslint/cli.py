"""Command-line interface for EnglishEslint."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from englisheslint import __version__
from englisheslint.blueprints import BLUEPRINTS, get_blueprint
from englisheslint.config import PROFILES, load_config
from englisheslint.engine import lint_file, lint_text
from englisheslint.formatters import format_agent, format_github, format_json, format_terminal
from englisheslint.rules import ALL_RULES, RULES_BY_ID
from englisheslint.scaffolding import scaffold_project

_LINTABLE_EXTS = {".tex", ".ltx", ".md", ".markdown", ".txt"}
_IGNORE_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build", ".claude", ".agents"}


def _collect_targets(raw_paths: list[str]) -> list[Path]:
    targets: list[Path] = []
    for item in raw_paths:
        p = Path(item)
        if not p.exists():
            raise FileNotFoundError(f"Path not found: {item}")
        if p.is_file():
            targets.append(p)
        elif p.is_dir():
            for child in sorted(p.rglob("*")):
                if any(part in _IGNORE_DIRS for part in child.parts):
                    continue
                if child.is_file() and child.suffix.lower() in _LINTABLE_EXTS:
                    targets.append(child)
    return targets


def _cmd_check(args: argparse.Namespace) -> int:
    search_dir = Path(args.paths[0]).resolve().parent if args.paths and Path(args.paths[0]).exists() else Path.cwd()
    cfg = load_config(
        config_path=Path(args.config) if args.config else None,
        profile_override=args.profile,
        search_dir=search_dir,
    )
    if args.min_score is not None:
        cfg.min_score = args.min_score
    if args.no_fail_on_errors:
        cfg.fail_on_errors = False

    code_paths = [Path(c) for c in (args.code or [])]
    for cp in code_paths:
        if not cp.exists():
            print(f"Error: --code path not found: {cp}", file=sys.stderr)
            return 2

    reports = []
    if args.stdin:
        text = sys.stdin.read()
        reports.append(
            lint_text(
                text,
                path=args.stdin_filename or "<stdin>",
                doc_format=args.doc_format,
                config=cfg,
                code_paths=code_paths or None,
            )
        )
    else:
        if not args.paths:
            print("Error: provide at least one file/directory path or use --stdin.", file=sys.stderr)
            return 2
        try:
            targets = _collect_targets(args.paths)
        except FileNotFoundError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 2
        if not targets:
            print("No lintable files (.tex, .md, .txt) found in the given path(s).", file=sys.stderr)
            return 2
        for t in targets:
            reports.append(
                lint_file(
                    t,
                    doc_format=args.doc_format,
                    config=cfg,
                    code_paths=code_paths or None,
                )
            )

    if args.format == "agent":
        output = format_agent(reports)
    elif args.format == "json":
        output = format_json(reports)
    elif args.format == "github":
        output = format_github(reports)
    else:
        use_color = False if args.no_color else None
        output = format_terminal(reports, show_sections=args.sections, use_color=use_color)

    if output:
        print(output)

    all_passed = all(r.passed for r in reports)
    return 0 if all_passed else 1


def _cmd_init(args: argparse.Namespace) -> int:
    target_dir = Path(args.dir).resolve()
    results = scaffold_project(
        project_dir=target_dir,
        profile=args.profile,
        with_claude_hook=args.claude_hook,
        force=args.force,
    )
    print(f"Initialized EnglishEslint in {target_dir} (profile: {args.profile}):")
    for path_str, status in results:
        print(f"  - {path_str}: {status}")
    print("\nClaude CLI and Antigravity CLI will now automatically pick up the rules and skills.")
    return 0


def _cmd_rules(args: argparse.Namespace) -> int:
    if args.id:
        rule_id = args.id.upper()
        rule = RULES_BY_ID.get(rule_id)
        if not rule:
            print(f"Unknown rule ID: {rule_id}", file=sys.stderr)
            return 2
        m = rule.meta
        print(f"{m.id} — {m.name} [{m.category}] (default: {m.default_severity.value})")
        print(f"Description: {m.description}")
        print(f"Why:         {m.why}")
        if m.example_bad:
            print(f"Bad:         {m.example_bad}")
        if m.example_good:
            print(f"Good:        {m.example_good}")
        return 0

    rules = ALL_RULES
    if args.category:
        rules = tuple(r for r in rules if r.meta.category == args.category)

    print(f"{'ID':<7} {'SEV':<8} {'CATEGORY':<12} {'NAME':<28} DESCRIPTION")
    print("-" * 105)
    for r in rules:
        m = r.meta
        print(f"{m.id:<7} {m.default_severity.value:<8} {m.category:<12} {m.name:<28} {m.description}")
    print(f"\nTotal rules: {len(rules)}. Inspect details with: englisheslint rules --id AI001")
    return 0


def _cmd_blueprint(args: argparse.Namespace) -> int:
    if not args.name:
        print("Available academic blueprints:")
        for key, bp in BLUEPRINTS.items():
            print(f"  - {key:<18} {bp.title} ({bp.audience})")
        print("\nRun: englisheslint blueprint imrad          (writing guide)")
        print("     englisheslint blueprint imrad --latex  (LaTeX starter template)")
        return 0

    try:
        bp = get_blueprint(args.name)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    content = bp.latex_skeleton if args.latex else bp.guide_markdown
    if args.output:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(content, encoding="utf-8")
        print(f"Wrote blueprint '{bp.key}' to {out_path}")
    else:
        print(content)
    return 0


def _cmd_profiles(_args: argparse.Namespace) -> int:
    print("Available academic profiles:\n")
    for name, data in PROFILES.items():
        print(f"  {name}")
        print(
            f"    min_score={data['min_score']} | max_sentence={data['max_sentence_words']}w "
            f"(err>{data['error_sentence_words']}w) | max_para={data['max_paragraph_words']}w | "
            f"max_fk={data['max_fk_grade']} | min_rhythm_std={data['min_burstiness_std']} | "
            f"contractions={'allow' if data['allow_contractions'] else 'forbid'}"
        )
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="englisheslint",
        description="EnglishEslint — Deterministic linter for clear, human-readable academic English.",
    )
    parser.add_argument("-V", "--version", action="version", version=f"englisheslint {__version__}")

    sub = parser.add_subparsers(dest="command", required=True)

    # check
    p_check = sub.add_parser("check", help="Lint LaTeX, Markdown, or text academic documents.")
    p_check.add_argument("paths", nargs="*", help="Files or directories to check.")
    p_check.add_argument(
        "-p", "--profile", choices=sorted(PROFILES.keys()), default=None, help="Academic writing profile."
    )
    p_check.add_argument(
        "--code",
        action="append",
        help="Source code file or directory to cross-check symbols mentioned in the paper (repeatable).",
    )
    p_check.add_argument("-c", "--config", help="Path to .englisheslint.yml or .englisheslint.json.")
    p_check.add_argument(
        "-f",
        "--format",
        choices=("text", "agent", "json", "github"),
        default="text",
        help="Output format (use 'agent' for Claude CLI / Antigravity CLI loops).",
    )
    p_check.add_argument("--doc-format", choices=("latex", "markdown", "text"), default=None, help="Force parser.")
    p_check.add_argument("--min-score", type=int, default=None, help="Override minimum passing score (0-100).")
    p_check.add_argument("--no-fail-on-errors", action="store_true", help="Do not fail strictly on ERROR issues.")
    p_check.add_argument("--sections", action="store_true", help="Show per-section readability metrics.")
    p_check.add_argument("--no-color", action="store_true", help="Disable ANSI colors.")
    p_check.add_argument("--stdin", action="store_true", help="Read document from stdin.")
    p_check.add_argument("--stdin-filename", default="<stdin>", help="Virtual filename when using --stdin.")
    p_check.set_defaults(func=_cmd_check)

    # init
    p_init = sub.add_parser(
        "init", help="Scaffold .englisheslint.yml, CLAUDE.md, AGENTS.md, and agent skills in a project."
    )
    p_init.add_argument("--dir", default=".", help="Target project directory (default: current directory).")
    p_init.add_argument(
        "-p", "--profile", choices=sorted(PROFILES.keys()), default="academic-clear", help="Default profile."
    )
    p_init.add_argument(
        "--claude-hook",
        action="store_true",
        help="Also register a Claude Code PostToolUse hook to auto-lint .tex files on Edit/Write.",
    )
    p_init.add_argument("--force", action="store_true", help="Overwrite existing EnglishEslint files.")
    p_init.set_defaults(func=_cmd_init)

    # rules
    p_rules = sub.add_parser("rules", help="List all linting rules or inspect one rule in detail.")
    p_rules.add_argument(
        "--category",
        choices=("lexical", "structural", "readability", "latex", "section", "code"),
        help="Filter rules by category.",
    )
    p_rules.add_argument("--id", help="Inspect a single rule by ID (e.g., AI001).")
    p_rules.set_defaults(func=_cmd_rules)

    # blueprint
    p_bp = sub.add_parser("blueprint", help="Print human academic article structures or LaTeX skeletons.")
    p_bp.add_argument("name", nargs="?", help="Blueprint name (omit to list all).")
    p_bp.add_argument("--latex", action="store_true", help="Output a starter LaTeX skeleton instead of the guide.")
    p_bp.add_argument("-o", "--output", help="Write output to a file.")
    p_bp.set_defaults(func=_cmd_blueprint)

    # profiles
    p_prof = sub.add_parser("profiles", help="Show available writing profiles and thresholds.")
    p_prof.set_defaults(func=_cmd_profiles)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
