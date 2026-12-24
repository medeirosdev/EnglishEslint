"""Command-line interface for EnglishEslint."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable
from pathlib import Path

from englisheslint import __version__
from englisheslint.baseline import Baseline, BaselineError, ChangedLines, write_baseline
from englisheslint.blueprints import BLUEPRINTS, get_blueprint
from englisheslint.config import PROFILES, ConfigError, LintConfig, load_config
from englisheslint.engine import filter_report, lint_file, lint_text
from englisheslint.fixes import fix_reports
from englisheslint.formatters import format_agent, format_github, format_json, format_terminal
from englisheslint.html_report import format_html
from englisheslint.models import LintReport
from englisheslint.parsers import extract_code_inventory
from englisheslint.rules import ALL_RULES, RULES_BY_ID
from englisheslint.scaffolding import ScaffoldError, scaffold_project
from englisheslint.source import SourceError


def _fail(message: str) -> int:
    print(f"Error: {message}", file=sys.stderr)
    return 2


_LINTABLE_EXTS = {".tex", ".ltx", ".md", ".markdown", ".txt"}
_IGNORE_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build", ".claude", ".agents"}


def _collect_targets(raw_paths: list[str]) -> tuple[list[Path], set[Path]]:
    """Return the files to lint and, among them, those found by scanning a directory."""
    targets: dict[Path, None] = {}
    scanned: set[Path] = set()
    for item in raw_paths:
        p = Path(item)
        if not p.exists():
            raise FileNotFoundError(f"Path not found: {item}")
        if not p.is_dir():
            targets[p] = None
            continue
        for child in sorted(p.rglob("*")):
            if any(part in _IGNORE_DIRS for part in child.relative_to(p).parts):
                continue
            if child.is_file() and child.suffix.lower() in _LINTABLE_EXTS and child not in targets:
                targets[child] = None
                scanned.add(child)
    return list(targets), scanned


def _lint_paths(args: argparse.Namespace, config_for: Callable[[Path], LintConfig]) -> list[LintReport]:
    targets, scanned = _collect_targets(args.paths)
    inventory = extract_code_inventory([Path(c) for c in args.code]) if args.code else None
    reports: list[LintReport] = []
    included: set[Path] = set()
    for target in targets:
        report = lint_file(
            target,
            doc_format=args.doc_format,
            config=config_for(target),
            code_inventory=inventory,
            follow_inputs=not args.no_follow,
        )
        included.update(Path(f.path).resolve() for f in report.files[1:])
        reports.append(report)

    # In a directory scan, chapters are reported once, through the file that \\input's them.
    result = []
    for target, report in zip(targets, reports):
        if target in scanned and target.resolve() in included:
            continue
        if target in scanned and report.is_empty:
            print(f"Skipped {target}: no prose found", file=sys.stderr)
            continue
        result.append(report)
    return result


def _cmd_check(args: argparse.Namespace) -> int:
    if args.stdin and (args.fix or args.fix_dry_run or args.diff or args.baseline or args.write_baseline):
        return _fail("--stdin cannot be combined with --fix, --diff or baseline options.")
    if not args.stdin and not args.paths:
        return _fail("provide at least one file/directory path or use --stdin.")
    if args.write_baseline and (args.baseline or args.diff):
        return _fail("--write-baseline records every issue, so it cannot be combined with --baseline or --diff.")
    for code_path in args.code or []:
        if not Path(code_path).exists():
            return _fail(f"--code path not found: {code_path}")

    configs: dict[Path, LintConfig] = {}

    def config_for(target: Path) -> LintConfig:
        directory = target.resolve().parent
        if directory not in configs:
            cfg = load_config(
                config_path=Path(args.config) if args.config else None,
                profile_override=args.profile,
                search_dir=directory,
            )
            if args.min_score is not None:
                cfg.min_score = args.min_score
            if args.min_ai_score is not None:
                cfg.min_ai_score = args.min_ai_score
            if args.min_clarity_score is not None:
                cfg.min_clarity_score = args.min_clarity_score
            if args.no_fail_on_errors:
                cfg.fail_on_errors = False
            configs[directory] = cfg
        return configs[directory]

    if args.stdin:
        reports = [
            lint_text(
                sys.stdin.read(),
                path=args.stdin_filename,
                doc_format=args.doc_format,
                config=config_for(Path(args.stdin_filename)),
                code_paths=[Path(c) for c in args.code or []] or None,
            )
        ]
    else:
        reports = _lint_paths(args, config_for)
        if not reports:
            return _fail("no lintable prose (.tex, .md, .txt) found in the given path(s).")

    if args.write_baseline:
        total = write_baseline(Path(args.write_baseline), reports)
        print(f"Recorded {total} issue(s) in {args.write_baseline}")
        return 0

    def apply_filters() -> None:
        filters = []
        if args.baseline:
            filters.append(Baseline(Path(args.baseline)))
        if args.diff:
            filters.append(ChangedLines(args.diff))
        for report in reports:
            for active in filters:
                filter_report(report, lambda i, f=active, r=report: f.is_new(i, r), config_for(Path(report.path)))

    apply_filters()

    if args.fix or args.fix_dry_run:
        count, diff, warnings = fix_reports(reports, dry_run=args.fix_dry_run)
        for warning in warnings:
            print(f"Warning: {warning}", file=sys.stderr)
        if args.fix_dry_run:
            print(diff, end="")
            print(f"{count} fix(es) available; no file was changed.", file=sys.stderr)
            return 0
        print(f"Applied {count} fix(es).", file=sys.stderr)
        if count:
            reports = _lint_paths(args, config_for)
            apply_filters()

    if args.format == "agent":
        output = format_agent(reports)
    elif args.format == "json":
        output = format_json(reports)
    elif args.format == "github":
        output = format_github(reports)
    elif args.format == "html":
        output = format_html(reports)
    else:
        use_color = False if args.no_color or args.output else None
        output = format_terminal(reports, show_sections=args.sections, use_color=use_color)

    if args.output:
        Path(args.output).parent.mkdir(parents=True, exist_ok=True)
        Path(args.output).write_text(output.rstrip("\n") + "\n", encoding="utf-8")
        print(f"Report written to {args.output}", file=sys.stderr)
    elif output:
        print(output)

    return 0 if all(r.passed for r in reports) else 1


def _cmd_hook(_args: argparse.Namespace) -> int:
    """Claude Code PostToolUse hook: exit code 2 sends stderr back to the agent."""
    try:
        payload = json.load(sys.stdin)
        file_path = Path(payload["tool_input"]["file_path"])
    except (ValueError, KeyError, TypeError):
        return 0
    if file_path.suffix.lower() not in {".tex", ".ltx"} or not file_path.is_file():
        return 0
    report = lint_file(file_path, config=load_config(search_dir=file_path.resolve().parent))
    if report.passed or report.is_empty:
        return 0
    print(format_agent([report]), file=sys.stderr)
    return 2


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
        error_words = data["error_sentence_words"]
        error_note = f" (err>{error_words}w)" if error_words else ""
        print(f"  {name}")
        print(
            f"    min_ai_score={data['min_ai_score']} | min_clarity_score={data['min_clarity_score']} | "
            f"max_sentence={data['max_sentence_words']}w"
            f"{error_note} | max_para={data['max_paragraph_words']}w | "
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
        choices=("text", "agent", "json", "github", "html"),
        default="text",
        help="Output format (use 'agent' for Claude CLI / Antigravity CLI loops).",
    )
    p_check.add_argument("-o", "--output", metavar="FILE", help="Write the report to a file.")
    p_check.add_argument("--doc-format", choices=("latex", "markdown", "text"), default=None, help="Force parser.")
    p_check.add_argument("--min-score", type=int, default=None, help="Minimum for both scores (0-100).")
    p_check.add_argument("--min-ai-score", type=int, default=None, help="Minimum AI-pattern score (0-100).")
    p_check.add_argument("--min-clarity-score", type=int, default=None, help="Minimum clarity score (0-100).")
    p_check.add_argument("--no-fail-on-errors", action="store_true", help="Do not fail strictly on ERROR issues.")
    p_check.add_argument("--sections", action="store_true", help="Show per-section readability metrics.")
    p_check.add_argument("--no-color", action="store_true", help="Disable ANSI colors.")
    p_check.add_argument("--stdin", action="store_true", help="Read document from stdin.")
    p_check.add_argument("--stdin-filename", default="<stdin>", help="Virtual filename when using --stdin.")
    p_check.add_argument("--fix", action="store_true", help="Apply safe replacements to the files, then re-check.")
    p_check.add_argument("--fix-dry-run", action="store_true", help="Print the --fix changes as a diff and exit.")
    p_check.add_argument("--baseline", metavar="FILE", help="Hide the issues recorded in this baseline file.")
    p_check.add_argument("--write-baseline", metavar="FILE", help="Record all current issues as the baseline.")
    p_check.add_argument("--diff", metavar="REF", help="Report only issues on lines changed since this git reference.")
    p_check.add_argument("--no-follow", action="store_true", help="Do not read LaTeX \\input and \\include files.")
    p_check.set_defaults(func=_cmd_check)

    # hook
    p_hook = sub.add_parser("hook", help="Run as a Claude Code PostToolUse hook (reads the event from stdin).")
    p_hook.set_defaults(func=_cmd_hook)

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
    try:
        return args.func(args)
    except (ConfigError, SourceError, BaselineError, ScaffoldError, OSError) as exc:
        return _fail(str(exc))


if __name__ == "__main__":
    sys.exit(main())
