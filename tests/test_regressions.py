"""Regression tests for text that earlier versions dropped, garbled or misread."""

import json
from pathlib import Path

import pytest

from englisheslint.cli import main
from englisheslint.engine import lint_file, lint_text
from englisheslint.parsers import parse_document
from englisheslint.scaffolding import CLAUDE_HOOK_COMMAND


def _texts(source: str, fmt: str = "latex") -> list[str]:
    return [s.text for s in parse_document(source, doc_format=fmt).sentences]


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        (r"\noindent We test it.", ["We test it."]),
        (r"\label{sec:x} We test it.", ["We test it."]),
        ("\\begin{theorem}[Euler]\nEvery graph is finite.\n\\end{theorem}", ["Every graph is finite."]),
        (r"This is \textcolor{red}{important} text.", ["This is important text."]),
        ("We test \\textbf{one\ntwo} here.", ["We test one two here."]),
        ("One line\n% a comment\ncontinues here.", ["One line continues here."]),
        (r"M\"uller and Erd\H{o}s na\"{\i}vely agree.", ["Müller and Erdős naïvely agree."]),
        (r"\newcommand{\sys}{FooDB\xspace} We built \sys{} here.", ["We built FooDB here."]),
        (r"We keep this. \iffalse We drop this. \fi We keep that.", ["We keep this.", "We keep that."]),
        (r"See \href{http://x.org/a%20b}{the site} now.", ["See the site now."]),
        (r"Run \verb|a % b| twice.", ["Run a % b twice."]),
        (r"\ifthenelse{\boolean{x}}{Kept text.}{Lost text.}", ["Kept text."]),
        (r"\def\be{\begin{equation}}\def\ee{\end{equation}} Before it. \be x = y \ee After it.", ["Before it.", "After it."]),
        (r"We set $x \text{ if $y$ holds}$ here.", ["We set MATHTOKEN here."]),
        ("Before it.\n$$\nx\n\ny\n$$\nAfter it.", ["Before it.", "After it."]),
        (r"{\small Grouped text stays.}", ["Grouped text stays."]),
    ],
)
def test_latex_prose_survives(source, expected):
    assert _texts(source) == expected


def test_multiline_math_is_one_token():
    (sentence,) = parse_document("We set $x = a +\nb$ and stop.", doc_format="latex").sentences
    assert "$" not in sentence.text
    assert sentence.word_count == 4


def test_unbalanced_markup_does_not_swallow_the_document():
    doc = parse_document("Costs are $5 here.\n\n\\begin{table}\nNext paragraph stays.", doc_format="latex")
    assert "Next paragraph stays." in [s.text for s in doc.sentences]
    assert len(doc.warnings) == 2


@pytest.mark.parametrize(
    ("source", "fmt"),
    [
        (r"Recent studies have shown gains \citealp{smith2023}.", "latex"),
        ("Recent studies have shown gains \\cite{smith2023,\njones2024}.", "latex"),
        (r"Recent studies have shown gains.\cite{smith2023} More text follows.", "latex"),
        (r"Recent studies have shown gains \autocites[see][]{a}{b}.", "latex"),
        ("Recent studies have shown gains [@smith2023, p. 3].", "markdown"),
        ("Recent studies have shown gains [12].", "markdown"),
    ],
)
def test_citation_styles_are_recognised(source, fmt):
    report = lint_text(source, doc_format=fmt)
    assert "LX003" not in {i.rule_id for i in report.issues}
    assert parse_document(source, doc_format=fmt).citations


def test_captions_and_footnotes_are_linted_separately():
    tex = (
        "The cache is fast\\footnote{We tapestry of notes.} and small.\n"
        "\\begin{figure}\n\\includegraphics{x}\n\\caption[Short]{We delve into results.}\n\\end{figure}\n"
    )
    doc = parse_document(tex, doc_format="latex")
    kinds = {p.kind: p.text for p in doc.paragraphs}
    assert kinds["prose"] == "The cache is fast and small."
    assert kinds["caption"] == "We delve into results."
    issues = lint_text(tex, doc_format="latex").issues
    assert [(i.match, i.line) for i in issues if i.rule_id == "AI001"] == [("tapestry of", 1), ("delve into", 4)]


def test_markdown_front_matter_comments_and_html_are_not_prose():
    md = '---\ntitle: Delve into it\n---\n<!-- we\ndelve into -->\n<p align="center">Real text is here.</p>\n'
    assert _texts(md, "markdown") == ["Real text is here."]


def test_markdown_wrapped_and_loose_lists_stay_together():
    doc = parse_document("- **A:** first\n  continues\n\n- **B:** second\n\nAfter the list.", doc_format="markdown")
    assert [len(b.items) for b in doc.list_blocks] == [2]
    assert doc.list_blocks[0].bold_lead_count == 2
    assert [s.text for s in doc.sentences] == ["A: first continues", "B: second", "After the list."]


def test_markdown_inline_markup():
    md = "Costs are $5 and $10 with `__init__` and snake_case_x at [a link](http://a.b/c_(d)).\n\nTitle\n===\n\nBody text."
    doc = parse_document(md, doc_format="markdown")
    assert doc.sentences[0].text == "Costs are $5 and $10 with __init__ and snake_case_x at a link."
    assert doc.sections[-1].title == "Title"


def test_inline_code_is_not_judged_as_vocabulary():
    assert not lint_text(r"Call \texttt{bolster} twice.", doc_format="latex").issues


# -- \input ---------------------------------------------------------------------------------------


@pytest.fixture
def thesis(tmp_path: Path) -> Path:
    (tmp_path / "chapters").mkdir()
    (tmp_path / "main.tex").write_text(
        "\\begin{document}\n\\section{One}\nFirst text is here.\n\\input{chapters/a}\n% \\input{chapters/commented}\n"
        "Last text can bolster caches.\n\\input{chapters/missing}\n\\end{document}\n",
        encoding="utf-8",
    )
    (tmp_path / "chapters" / "a.tex").write_text(
        "\\section{Two}\n\nWe delve into chapters.\n\\input{main}\n", encoding="utf-8"
    )
    return tmp_path


def test_inputs_are_followed_with_original_positions(thesis: Path):
    report = lint_file(thesis / "main.tex")
    found = [(Path(i.path).name, i.line, i.column, i.match) for i in report.issues if i.rule_id == "AI001"]
    assert found == [("a.tex", 3, 4, "delve into"), ("main.tex", 6, 15, "bolster")]
    assert any("chapters/missing" in w for w in report.warnings)
    assert any("circular" in w for w in report.warnings)
    assert not any("commented" in w for w in report.warnings)


def test_directory_scan_reports_included_files_once(thesis: Path, capsys):
    main(["check", str(thesis), "--format", "json"])
    payload = json.loads(capsys.readouterr().out)
    assert Path(payload["path"]).name == "main.tex"
    main(["check", str(thesis / "main.tex"), "--no-follow", "--format", "agent"])
    assert "a.tex:" not in capsys.readouterr().out


# -- command line ---------------------------------------------------------------------------------


def test_directory_names_above_the_target_are_not_ignored(tmp_path: Path, capsys):
    paper = tmp_path / "build" / "paper"
    (paper / "node_modules").mkdir(parents=True)
    (paper / "a.md").write_text("We test the cache.\n")
    (paper / "node_modules" / "b.md").write_text("We delve into it.\n")
    assert main(["check", str(paper)]) == 0
    assert "b.md" not in capsys.readouterr().out


def test_empty_documents_do_not_pass(tmp_path: Path, capsys):
    empty = tmp_path / "a.tex"
    empty.write_text("% nothing\n")
    assert main(["check", str(empty)]) == 1
    assert "no prose found" in capsys.readouterr().out
    (tmp_path / "b.tex").write_text("We test the cache.\n")
    assert main(["check", str(tmp_path)]) == 0


def test_legacy_encoding_is_read(tmp_path: Path):
    path = tmp_path / "a.tex"
    path.write_bytes("The café is good.\n".encode("latin-1"))
    assert lint_file(path).word_count == 4


def test_github_format_escapes_and_explains_low_scores(tmp_path: Path, capsys):
    path = tmp_path / "a,b.md"
    path.write_text("We utilize 5% of it.\n")
    assert main(["check", str(path), "--format", "github", "--min-score", "100"]) == 1
    out = capsys.readouterr().out
    assert "a%2Cb.md,line=1,col=4::" in out
    assert "below the minimum" in out


# -- init and hook --------------------------------------------------------------------------------


def test_init_refuses_to_overwrite_broken_settings(tmp_path: Path, capsys):
    settings = tmp_path / ".claude" / "settings.json"
    settings.parent.mkdir()
    broken = '{"permissions": {"allow": ["Bash(ls)"]},}'
    settings.write_text(broken)
    assert main(["init", "--dir", str(tmp_path), "--claude-hook"]) == 2
    assert settings.read_text() == broken
    assert not (tmp_path / "CLAUDE.md").exists()
    assert "not valid JSON" in capsys.readouterr().err


def test_init_keeps_settings_and_upgrades_the_old_hook(tmp_path: Path, capsys):
    settings = tmp_path / ".claude" / "settings.json"
    settings.parent.mkdir()
    old = "python3 -c \"sys.exit(subprocess.call(['englisheslint','check',p]))\""
    settings.write_text(
        json.dumps(
            {
                "permissions": {"allow": ["Bash(ls)"]},
                "hooks": {"PostToolUse": [{"matcher": "Edit", "hooks": [{"type": "command", "command": old}]}]},
            }
        )
    )
    assert main(["init", "--dir", str(tmp_path), "--claude-hook"]) == 0
    data = json.loads(settings.read_text())
    assert data["permissions"] == {"allow": ["Bash(ls)"]}
    assert [h["command"] for e in data["hooks"]["PostToolUse"] for h in e["hooks"]] == [CLAUDE_HOOK_COMMAND]


def test_hook_sends_failures_to_stderr_with_exit_code_2(tmp_path: Path, capsys, monkeypatch):
    import io

    def run(path: Path) -> int:
        monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps({"tool_input": {"file_path": str(path)}})))
        return main(["hook"])

    bad, good, other = tmp_path / "bad.tex", tmp_path / "good.tex", tmp_path / "x.py"
    bad.write_text("We delve into it.\n")
    good.write_text("We test the cache.\n")
    other.write_text("delve into")
    assert run(bad) == 2
    captured = capsys.readouterr()
    assert "RESULT: FAIL" in captured.err
    assert captured.out == ""
    assert run(good) == 0
    assert run(other) == 0
    assert run(tmp_path / "gone.tex") == 0
