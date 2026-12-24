"""Tests for the CLI commands, formatters, blueprints, and `init` scaffolding."""

import json
from pathlib import Path

from englisheslint.cli import main

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = ROOT / "examples"


def test_cli_check_exit_codes_and_formats(capsys):
    # Failing AI paper returns exit code 1
    rc_bad = main(["check", str(EXAMPLES / "ai_slop_paper.tex"), "--format", "agent"])
    out_bad = capsys.readouterr().out
    assert rc_bad == 1
    assert "RESULT: FAIL" in out_bad
    assert "NEXT_ACTION:" in out_bad

    # Passing human paper returns exit code 0 and valid JSON
    rc_good = main(
        [
            "check",
            str(EXAMPLES / "human_academic_paper.tex"),
            "--code",
            str(EXAMPLES / "sample_code"),
            "--format",
            "json",
        ]
    )
    out_good = capsys.readouterr().out
    assert rc_good == 0
    payload = json.loads(out_good)
    assert payload["passed"] is True
    assert payload["score"] >= 90
    assert payload["metrics"]["code_symbols_matched"] >= 3


def test_cli_rules_blueprint_and_profiles(capsys):
    assert main(["rules"]) == 0
    out_rules = capsys.readouterr().out
    assert "AI001" in out_rules
    assert "CG001" in out_rules

    assert main(["rules", "--id", "LX001"]) == 0
    out_detail = capsys.readouterr().out
    assert "ai-bold-lead-bullets" in out_detail

    assert main(["blueprint", "imrad", "--latex"]) == 0
    out_bp = capsys.readouterr().out
    assert r"\begin{abstract}" in out_bp

    assert main(["profiles"]) == 0
    out_prof = capsys.readouterr().out
    assert "academic-clear" in out_prof


def test_cli_init_scaffolds_claude_and_antigravity_files(tmp_path: Path, capsys):
    rc = main(["init", "--dir", str(tmp_path), "--profile", "academic-clear", "--claude-hook"])
    capsys.readouterr()
    assert rc == 0

    assert (tmp_path / ".englisheslint.yml").is_file()
    assert (tmp_path / "CLAUDE.md").is_file()
    assert (tmp_path / "AGENTS.md").is_file()
    assert (tmp_path / ".claude" / "skills" / "englisheslint" / "SKILL.md").is_file()
    assert (tmp_path / ".agents" / "skills" / "englisheslint" / "SKILL.md").is_file()

    settings_file = tmp_path / ".claude" / "settings.json"
    assert settings_file.is_file()
    settings = json.loads(settings_file.read_text(encoding="utf-8"))
    assert "PostToolUse" in settings["hooks"]

    # Re-running init without --force should be idempotent and not duplicate sections
    rc2 = main(["init", "--dir", str(tmp_path), "--claude-hook"])
    capsys.readouterr()
    assert rc2 == 0
    claude_text = (tmp_path / "CLAUDE.md").read_text(encoding="utf-8")
    assert claude_text.count("<!-- ENGLISHESLINT:START -->") == 1
