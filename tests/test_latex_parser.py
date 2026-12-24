"""Tests for the LaTeX and Markdown parsers."""

from englisheslint.parsers import parse_document, parse_latex


def test_latex_skips_preamble_comments_and_math_while_keeping_line_numbers():
    tex = r"""\documentclass{article}
% This preamble mentions delve into and should be ignored
\title{Delve into Ignored Preamble}
\begin{document}
\section{Introduction}
We measure a 15\% speedup on $f(x) = x^2 + 1$ in our test \cite{doe2024}. % delve into comment
\begin{equation}
y = \sum_{i=1}^{n} x_i
\end{equation}
Second paragraph starts cleanly on line ten.
\end{document}
"""
    doc = parse_latex(tex, path="test.tex")
    assert len(doc.sections) == 1
    sec = doc.sections[0]
    assert sec.title == "Introduction"
    assert sec.kind == "introduction"
    assert len(sec.paragraphs) == 2

    # First sentence is on line 6, has citation, keeps 15%, strips comment
    s1 = sec.paragraphs[0].sentences[0]
    assert s1.line == 6
    assert s1.has_citation is True
    assert "15%" in s1.text
    assert "delve" not in s1.text.lower()
    assert len(doc.citations) == 1

    # Second paragraph starts on line 10 (equation lines 7-9 skipped cleanly)
    s2 = sec.paragraphs[1].sentences[0]
    assert s2.line == 10
    assert "Second paragraph" in s2.text


def test_latex_fragment_without_begin_document():
    frag = r"""\section{Methodology}
We implement \texttt{AdaptiveBatchScheduler} with \textbf{bounded} queues.
"""
    doc = parse_latex(frag, path="method.tex")
    assert doc.sections[0].kind == "methodology"
    assert doc.sections[0].sentences[0].line == 2
    assert "AdaptiveBatchScheduler" in [tok for _, tok, _ in doc.code_tokens]
    assert "bounded queues" in doc.sections[0].sentences[0].text


def test_latex_abbreviations_do_not_break_sentences():
    tex = r"""\section{Results}
As shown in Fig. 2, e.g., Smith et al. report 3.14 ms latency vs. 5.20 ms in prior work.
The next sentence starts here.
"""
    doc = parse_latex(tex)
    sents = doc.sentences
    assert len(sents) == 2
    assert "3.14 ms" in sents[0].text
    assert sents[1].text.startswith("The next sentence")


def test_latex_handles_iflong_conditionals_and_data_macros():
    tex = r"""\begin{document}
\section{Results}
\iflong
On \N{bench/repos} repos, PPR caught \NP{rep/clean/k}{?} regressions.
\else
This alternate short branch should be skipped cleanly.
\fi
\end{document}
"""
    doc = parse_latex(tex, path="cond.tex")
    assert len(doc.sentences) == 1
    s = doc.sentences[0]
    assert "bench/repos" not in s.text
    assert "alternate short branch" not in s.text
    assert s.word_count == 7


def test_latex_detects_bold_lead_list_items():
    tex = r"""\section{Contributions}
\begin{itemize}
  \item \textbf{Speed:} Runs fast on CPU.
  \item \textbf{Memory:} Uses less RAM.
\end{itemize}
"""
    doc = parse_latex(tex)
    assert len(doc.list_blocks) == 1
    lb = doc.list_blocks[0]
    assert lb.line == 2
    assert lb.bold_lead_count == 2
    assert len(lb.items) == 2


def test_markdown_parser_extracts_sections_code_and_bold_lists():
    md = """# Abstract
This report evaluates cache latency.

## Methodology
We run `compute_backoff_delay` inside a worker loop.

```python
# delve into inside code fence should be ignored
x = 1
```

- **Fast:** Low latency.
- **Simple:** Small footprint.
"""
    doc = parse_document(md, path="report.md")
    assert doc.doc_format == "markdown"
    assert [s.kind for s in doc.sections] == ["abstract", "methodology"]
    assert any(tok == "compute_backoff_delay" for _, tok, _ in doc.code_tokens)
    assert all("delve" not in s.text.lower() for s in doc.sentences)
    assert doc.list_blocks[0].bold_lead_count == 2
