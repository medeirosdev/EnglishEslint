"""Tests for configuration checks, suppression comments, baselines, --diff and --fix."""

import subprocess
from pathlib import Path

import pytest

from englisheslint.cli import main
from englisheslint.config import ConfigError, load_config
from englisheslint.engine import lint_text


def _load(tmp_path: Path, text: str):
    path = tmp_path / ".englisheslint.yml"
    path.write_text(text, encoding="utf-8")
    return load_config(path)


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("profile: academic-cler", "did you mean 'academic-clear'"),
        ("rules:\n  AI001: erorr", "did you mean 'error'"),
        ("rules:\n  ZZ999: off", "unknown rule 'ZZ999'"),
        ("max_sentense_words: 3", "did you mean 'max_sentence_words'"),
        ("min_score: high", "must be a non-negative number"),
        ("fail_on_errors: 1", "must be true or false"),
        ("ignore_terms:\n  a: b", "must be a list"),
        ("just text", "line 1"),
        ("min_score: 1\nmin_score: 2", "duplicate key"),
    ],
)
def test_invalid_config_is_rejected(tmp_path: Path, text, message):
    with pytest.raises(ConfigError, match=message):
        _load(tmp_path, text)


def test_config_errors_exit_cleanly(tmp_path: Path, capsys):
    (tmp_path / ".englisheslint.yml").write_text("profile: nope\n")
    (tmp_path / "a.md").write_text("Text.\n")
    assert main(["check", str(tmp_path / "a.md")]) == 2
    assert "unknown profile 'nope'" in capsys.readouterr().err


def test_yaml_quotes_and_comments(tmp_path: Path):
    cfg = _load(
        tmp_path,
        'custom_banlist:  # ours\n  "C# magic: v2": "plain # code"\n  don\'t care: ignore # why\n'
        'ignore_terms: ["a, b", c]\nrules:\n  # nothing yet\n',
    )
    assert cfg.custom_banlist == {"c# magic: v2": "plain # code", "don't care": "ignore"}
    assert cfg.ignore_terms == {"a, b", "c"}


def test_config_inside_the_checked_directory_applies(tmp_path: Path, capsys):
    (tmp_path / ".englisheslint.yml").write_text("rules:\n  AI001: off\n")
    (tmp_path / "a.md").write_text("We delve into caches.\n")
    assert main(["check", str(tmp_path)]) == 0


def test_banlist_works_without_ai001(tmp_path: Path):
    cfg = _load(tmp_path, 'rules:\n  AI001: off\ncustom_banlist:\n  "magic box": model\n')
    report = lint_text("We delve into a magic box.", config=cfg)
    assert [(i.rule_id, i.match) for i in report.issues] == [("CB001", "magic box")]
    cfg = _load(tmp_path, "custom_banlist:\n  delve into: apply\n")
    assert [i.rule_id for i in lint_text("We delve into it.", config=cfg).issues] == ["CB001"]


# -- suppression ----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("source", "fmt", "remaining"),
    [
        ("% englisheslint-disable-next-line AI001 -- quote\nWe delve into it.\nWe delve into it.", "latex", [3]),
        ("We delve into it. % englisheslint-disable-line\nWe delve into it.", "latex", [2]),
        ("% englisheslint-disable AI001\nWe delve into.\n% englisheslint-enable AI001\nWe delve into.", "latex", [4]),
        ("% englisheslint-disable\nWe delve into.\n% englisheslint-enable AI001\nWe delve into.", "latex", [4]),
        ("% englisheslint-disable-next-line AI005\nWe delve into it.", "latex", [2]),
        ("% englisheslint-disable-next-line AI999\nWe delve into it.", "latex", [2]),
        ("<!-- englisheslint-disable-next-line AI001 -->\nWe delve into it.\nWe delve into it.", "markdown", [3]),
        ("```\n<!-- englisheslint-disable -->\n```\nWe delve into it.", "markdown", [4]),
    ],
)
def test_suppression_comments(source, fmt, remaining):
    report = lint_text(source, doc_format=fmt)
    assert [i.line for i in report.issues if i.rule_id == "AI001"] == remaining


def test_unknown_rule_in_suppression_warns():
    report = lint_text("% englisheslint-disable-next-line AI999\nWe test it.", doc_format="latex")
    assert "AI999" in report.warnings[0]


def test_suppression_in_a_chapter_does_not_leak(tmp_path: Path, capsys):
    (tmp_path / "a.tex").write_text("% englisheslint-disable\nWe delve into it.\n")
    (tmp_path / "main.tex").write_text("\\input{a}\nWe delve into it.\n")
    assert main(["check", str(tmp_path / "main.tex"), "--format", "agent"]) == 1
    out = capsys.readouterr().out
    assert "main.tex:2 [ERROR] [AI001]" in out
    assert "a.tex:2" not in out
    assert "1 suppressed" in out


# -- baseline and diff ----------------------------------------------------------------------------


def test_baseline_hides_known_issues_only(tmp_path: Path, capsys):
    paper, baseline = tmp_path / "a.md", tmp_path / "base.json"
    paper.write_text("We delve into it.\n")
    assert main(["check", str(paper), "--write-baseline", str(baseline)]) == 0
    assert main(["check", str(paper), "--baseline", str(baseline)]) == 0
    paper.write_text("New opening text.\n\nWe delve into it.\n\nWe delve into it.\n")
    capsys.readouterr()
    assert main(["check", str(paper), "--baseline", str(baseline), "--format", "agent"]) == 1
    out = capsys.readouterr().out
    assert out.count("[AI001]") == 1
    assert "1 hidden" in out


def test_bad_baseline_is_an_error(tmp_path: Path, capsys):
    (tmp_path / "a.md").write_text("Text here.\n")
    (tmp_path / "b.json").write_text("[]")
    assert main(["check", str(tmp_path / "a.md"), "--baseline", str(tmp_path / "b.json")]) == 2
    assert main(["check", str(tmp_path / "a.md"), "--baseline", str(tmp_path / "gone.json")]) == 2


def test_diff_reports_changed_lines_only(tmp_path: Path, capsys):
    def git(*args: str) -> None:
        identity = ["-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false"]
        subprocess.run(["git", "-C", str(tmp_path), *identity, *args], check=True, capture_output=True)

    paper = tmp_path / "a.md"
    paper.write_text("We delve into old text.\n\nPlain text.\n")
    git("init")
    git("add", ".")
    git("commit", "-m", "x")
    assert main(["check", str(paper), "--diff", "HEAD"]) == 0
    paper.write_text("We delve into old text.\n\nWe delve into new text.\n")
    (tmp_path / "new.md").write_text("We delve into a new file.\n")
    capsys.readouterr()
    assert main(["check", str(tmp_path), "--diff", "HEAD", "--format", "agent"]) == 1
    out = capsys.readouterr().out
    assert "a.md:3 " in out
    assert "a.md:1 " not in out
    assert "new.md:1 " in out
    assert main(["check", str(paper), "--diff", "no-such-ref"]) == 2


# -- fix ------------------------------------------------------------------------------------------


def _fix(tmp_path: Path, text: str, name: str = "a.tex") -> str:
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    main(["check", str(path), "--fix"])
    return path.read_text(encoding="utf-8")


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ("It failed due to the\nfact that queues filled.", "It failed because queues filled."),
        ("Due to the fact that it fails, we stop.", "Because it fails, we stop."),
        ("It is worth noting that latency rose.", "Latency rose."),
        ("It is worth noting that $x$ rose.", "It is worth noting that $x$ rose."),
        ("We don't \\emph{utilize} it.", "We do not \\emph{use} it."),
        ("They said ``we utilize it'' twice.", "They said ``we utilize it'' twice."),
        ("In \\textbf{order} to win we wait.", "In \\textbf{order} to win we wait."),
        ("A **bold** claim.", "A \\textbf{bold} claim."),
        ("We utilize it. % englisheslint-disable-line", "We utilize it. % englisheslint-disable-line"),
        ("% We utilize it.\nWe delve into it.", "% We utilize it.\nWe delve into it."),
    ],
)
def test_fix_changes_only_what_is_safe(tmp_path: Path, before, after):
    assert _fix(tmp_path, before) == after


def test_fix_reaches_input_files_and_keeps_file_format(tmp_path: Path):
    child = tmp_path / "a.tex"
    child.write_bytes("Na café:\r\nwe utilize it.\r\n".encode("cp1252"))
    _fix(tmp_path, "Start. \\input{a} We utilize it.\n", "main.tex")
    assert child.read_bytes() == "Na café:\r\nwe use it.\r\n".encode("cp1252")
    assert (tmp_path / "main.tex").read_text() == "Start. \\input{a} We use it.\n"


def test_fix_dry_run_leaves_files_alone(tmp_path: Path, capsys):
    path = tmp_path / "a.md"
    path.write_text("We utilize it.\n")
    assert main(["check", str(path), "--fix-dry-run"]) == 0
    assert "+We use it." in capsys.readouterr().out
    assert path.read_text() == "We utilize it.\n"
