"""Tests for the two scores, stacked AI phrasing, LaTeX cross-references, acronyms, and the HTML report."""

import json
import re
from pathlib import Path

import pytest

from englisheslint.cli import main
from englisheslint.config import get_profile, load_config
from englisheslint.engine import compute_score, lint_file, lint_text
from englisheslint.models import Issue, Severity

# -- scores ---------------------------------------------------------------------------------------


def test_ai_patterns_and_clarity_are_scored_separately():
    wordy = lint_text("We utilize the cache in order to win.")
    assert wordy.ai_score == 100
    assert wordy.clarity_score < 100
    cliche = lint_text("We delve into the cache.")
    assert cliche.ai_score < 100
    assert cliche.clarity_score == 100
    assert cliche.score == cliche.ai_score


def test_score_does_not_depend_on_length():
    issue = Issue("RD001", Severity.WARNING, 1, "x")
    assert compute_score([issue] * 10, 4500) == compute_score([issue] * 40, 18000)


def test_each_score_has_its_own_minimum(tmp_path: Path, capsys):
    paper = tmp_path / "a.md"
    paper.write_text("We utilize the cache in order to win.\n")
    assert main(["check", str(paper), "--min-clarity-score", "100"]) == 1
    assert main(["check", str(paper), "--min-ai-score", "100"]) == 0
    assert main(["check", str(paper), "--min-score", "100"]) == 1
    capsys.readouterr()
    main(["check", str(paper), "--format", "json"])
    scores = json.loads(capsys.readouterr().out)["scores"]
    assert scores["ai_patterns"] == {"score": 100, "threshold": 90}


def test_min_score_in_the_config_sets_both(tmp_path: Path):
    path = tmp_path / ".englisheslint.yml"
    path.write_text("min_score: 70\nmin_ai_score: 95\n")
    cfg = load_config(path)
    assert (cfg.min_ai_score, cfg.min_clarity_score) == (95, 70)


def test_only_the_strict_profile_treats_long_sentences_as_errors():
    text = "The " + "very " * 45 + "long sentence ends."
    clear, strict = (lint_text(text, config=get_profile(p)) for p in ("academic-clear", "academic-strict"))
    assert clear.error_count == 0
    assert strict.error_count == 1


# -- stacked phrasing -----------------------------------------------------------------------------


def _ai007(text: str) -> list[Issue]:
    return [i for i in lint_text(text, doc_format="text").issues if i.rule_id == "AI007"]


def test_stock_phrases_count_only_when_stacked():
    assert not _ai007("Our findings match the model.")
    assert not _ai007("Our findings match the model. Our findings hold.")
    pair = _ai007("Our findings match the model. This has important implications.")
    assert [i.severity for i in pair] == [Severity.WARNING] * 2
    trio = _ai007("Our findings match. This has important implications. It gives valuable insights.")
    assert [i.severity for i in trio] == [Severity.ERROR] * 3


def test_stock_phrases_far_apart_are_not_stacked():
    filler = "The queue holds ten items. " * 60
    assert not _ai007(f"Our findings match the model. {filler}This has important implications.")


# -- references -----------------------------------------------------------------------------------


def _document(body: str, preamble: str = "") -> str:
    return f"\\documentclass{{article}}\n{preamble}\n\\begin{{document}}\nPlain text is here.\n{body}\n\\end{{document}}\n"


def _found(body: str, rule: str, preamble: str = "") -> list[str]:
    report = lint_text(_document(body, preamble), doc_format="latex")
    return [i.match for i in report.issues if i.rule_id == rule]


@pytest.mark.parametrize(
    ("body", "preamble", "expected"),
    [
        (r"See \ref{a} and \label{b}.", "", ["a"]),
        (r"See \ref{a} and \label{a}.", "", []),
        (r"See \cref{a,b} and \label{a}.", "", ["b"]),
        (r"See \ref{f(x,y)} and \label{f(x,y)}.", "", []),
        ("Text. % \\ref{a}", "", []),
        (r"Run \verb|\ref{a}| now.", "", []),
        (r"See \figref{a}. \label{fig:a}", r"\newcommand{\figref}[1]{Fig.~\ref{fig:#1}}", []),
        (r"See \figref{b}. \label{fig:a}", r"\newcommand{\figref}[1]{Fig.~\ref{fig:#1}}", ["fig:b"]),
        ("\\begin{lstlisting}[caption=x, label=code]\nx\n\\end{lstlisting}\nSee \\ref{code}.", "", []),
        (r"See \ref{a}.", r"\externaldocument{other}", []),
    ],
)
def test_undefined_references(body, preamble, expected):
    assert _found(body, "LX005", preamble) == expected


def test_reference_suggestion_names_the_closest_label():
    report = lint_text(_document(r"See \ref{fig:latncy}. \label{fig:latency}"), doc_format="latex")
    (issue,) = (i for i in report.issues if i.rule_id == "LX005")
    assert "fig:latency" in issue.suggestion
    assert (issue.line, issue.column) == (5, 5)


def test_fragments_are_not_checked_for_references():
    assert not lint_text(r"\section{A} See \ref{elsewhere}.", doc_format="latex").issues


def test_uncited_floats():
    figure = "\\begin{figure}\\caption{Text here.}\\label{fig:%s}\\end{figure}\n"
    assert _found(figure % "a" + figure % "b" + r"See \ref{fig:a}.", "LX006") == ["fig:b"]
    assert _found("\\begin{figure}\\caption{Text here.}\\end{figure}", "LX006") == []


def _bib_issues(directory: Path, body: str) -> list[str]:
    (directory / "main.tex").write_text(_document(body))
    return [i.match for i in lint_file(directory / "main.tex").issues if i.rule_id == "LX007"]


def test_missing_bibliography_entries(tmp_path: Path):
    (tmp_path / "refs.bib").write_text("@string{x = {y}}\n@article{Smith2020,\n title={A}}\n@book{ lee2021 , ids={old1, old2}}\n")
    body = "Text \\cite{smith2020, ghost2023}. \\citep[p.~3]{lee2021,old2} \\nocite{*}\n\\bibliography{refs}"
    assert _bib_issues(tmp_path, body) == ["ghost2023"]


def test_missing_bib_file_warns_or_falls_back_to_bbl(tmp_path: Path):
    body = "Text \\cite{a, ghost}.\n\\bibliography{refs}"
    assert _bib_issues(tmp_path, body) == []
    assert any("refs.bib" in w for w in lint_file(tmp_path / "main.tex").warnings)
    label = r"[{A et~al.(2013{\natexlab{a}})A, {\v{C}} and" + "\n B}]"
    (tmp_path / "main.bbl").write_text("\\begin{thebibliography}{1}\n\\bibitem" + label + "{a}\nText.\n\\end{thebibliography}")
    assert _bib_issues(tmp_path, body) == ["ghost"]


def test_embedded_bibliography(tmp_path: Path):
    body = "Text \\cite{a, ghost}.\n\\begin{thebibliography}{1}\\bibitem[\\protect\\citeauthoryear{X}{Y}{1}]{a} T.\\end{thebibliography}"
    assert _bib_issues(tmp_path, body) == ["ghost"]


# -- acronyms -------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("The GRNN runs. The GRNN stops. The GRNN ends.", ["GRNN"]),
        ("The GRNN runs. The GRNN stops.", []),
        ("A gated net (GRNN) runs. The GRNN stops. The GRNN ends.", []),
        ("The GRNN (gated recurrent net) runs. The GRNN stops. The GRNN ends.", []),
        ("The CPU runs. The CPU stops. The CPU ends.", []),
        ("Answer RQ1 now. Then RQ1 again. Close RQ1.", []),
    ],
)
def test_undefined_acronyms(text, expected):
    issues = lint_text(text, doc_format="text").issues
    assert [i.match for i in issues if i.rule_id == "AC002"] == expected


# -- HTML -----------------------------------------------------------------------------------------


def test_html_report_marks_issues_and_escapes_text(tmp_path: Path, capsys):
    paper, out = tmp_path / "a.txt", tmp_path / "sub" / "r.html"
    paper.write_text("We delve into <script>alert(1)</script> & caches.\n\nWe utilize it.\n")
    assert main(["check", str(paper), "--format", "html", "-o", str(out)]) == 1
    page = out.read_text(encoding="utf-8")
    assert "<mark class='ai'>delve into</mark>" in page
    assert "<mark class='clarity'>utilize</mark>" in page
    assert "<script>alert" not in page
    assert page.count("<script>") == 1
    assert not re.search(r"""(?:src|href)=["']""", page)
    numbers = [int(n) for n in re.findall(r"<li class='\w+'><b>(\d+)\.", page)]
    assert numbers == list(range(1, len(numbers) + 1))
    assert capsys.readouterr().out == ""


def test_html_report_covers_every_issue():
    from englisheslint.html_report import format_html

    path = Path(__file__).resolve().parent.parent / "examples" / "ai_slop_paper.tex"
    report = lint_file(path)
    assert format_html([report]).count("<li class=") == len(report.issues)
