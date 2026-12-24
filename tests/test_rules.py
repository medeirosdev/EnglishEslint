"""Unit tests covering all EnglishEslint academic rules."""

from pathlib import Path

from englisheslint.config import get_profile
from englisheslint.engine import lint_text
from englisheslint.rules import ALL_RULES


def _ids(text: str, fmt: str = "latex", profile: str = "academic-clear", code_paths=None) -> set[str]:
    report = lint_text(text, doc_format=fmt, config=get_profile(profile), code_paths=code_paths)
    return {i.rule_id for i in report.issues}


def test_registry_has_all_34_rules():
    assert len(ALL_RULES) == 34


def test_lexical_rules_ai001_to_ai006_and_ac001():
    assert "AI001" in _ids(r"\section{Intro} This study delves into a rich tapestry of methods.")
    assert "AI002" in _ids(r"\section{Intro} In today's rapidly evolving landscape, caching matters.")
    assert "AI003" in _ids(r"\section{Intro} It is worth noting that latency increased due to the fact that queues filled.")
    assert "AI004" in _ids(r"\section{Intro} We conduct an evaluation of the cache to achieve an improvement in speed.")
    assert "AI005" in _ids(r"\section{Intro} We utilize this tool to elucidate the aforementioned behavior.")
    assert "AI006" in _ids(r"\section{Intro} Our groundbreaking design dramatically outperforms prior models.")
    assert "AC001" in _ids(r"\section{Intro} We don't remove outliers because there are a lot of cases.")

    # Contractions allowed in report-tech profile
    report = lint_text(
        r"\section{Intro} We don't restart the worker during measurements.",
        doc_format="latex",
        config=get_profile("report-tech"),
    )
    assert "AC001" not in {i.rule_id for i in report.issues}


def test_structural_rules_st001_to_st006():
    assert "ST001" in _ids(
        r"\section{Intro} It is not just a faster queue, it is a new way to schedule requests."
    )
    assert "ST001" in _ids(
        r"\section{Intro} Not only does the cache cut misses, it also reduces tail latency."
    )
    assert "ST002" in _ids(
        r"\section{Intro} The scheduler is robust, scalable, and efficient under load."
    )
    # Technical non-buzzword triad should NOT trigger ST002
    assert "ST002" not in _ids(
        r"\section{Results} We report precision, recall, and latency across all datasets."
    )
    assert "ST003" in _ids(
        r"\section{Intro} The worker---running in isolation---buffers packets---until flush completes."
    )
    assert "ST004" in _ids(
        r"\section{Intro} Furthermore, we test CPU load. Moreover, we log disk latency."
    )
    assert "ST005" in _ids(
        r"\section{Method} Data was collected from five nodes. Features were extracted offline. "
        r"The model was trained for ten epochs."
    )
    assert "ST006" in _ids(
        r"\section{Conclusion} In conclusion, this paper has explored caching and opens exciting avenues for future research."
    )


def test_readability_rules_rd001_to_rd005():
    # RD001: Long sentence (>28 words)
    long_sent = (
        r"\section{Method} The distributed batching controller inspects incoming request headers "
        r"across every active worker queue before estimating memory pressure and adjusting the "
        r"next scheduling window so that memory usage remains bounded under peak traffic."
    )
    assert "RD001" in _ids(long_sent, profile="academic-strict")
    assert "RD001" not in _ids(long_sent)

    # RD002: Low burstiness (6 uniform ~16-word sentences -> std near 0)
    uniform = r"\section{Method} " + " ".join(
        [
            "The worker thread reads sixteen short tokens from the local queue before starting each batch.",
            "The memory pool stores sixteen small items inside the shared buffer while waiting for sync.",
            "The network stack sends sixteen clean frames across the wired link during every single cycle.",
            "The timer module logs sixteen exact values into the audit file after finishing each stage.",
            "The cache layer keeps sixteen fresh keys inside the active table until timeout takes place.",
            "The parser unit checks sixteen input rows against the schema rules before writing clean data.",
        ]
    )
    assert "RD002" in _ids(uniform)

    # RD003: Wall of text (>150 words in one paragraph)
    wall = r"\section{Body} " + " ".join(
        [f"Experiment {i} measured queue latency at {10 + i} milliseconds on node alpha." for i in range(18)]
    )
    assert "RD003" in _ids(wall)

    # RD004: High FK grade ceiling (academic-simple limit is 12.5)
    dense = (
        r"\section{Theory} "
        r"Multidimensional electrophysiological parameterization characterizes computational synchronization "
        r"heterogeneity across interconnected architectural subsystems during asynchronous institutional experimentation. "
        r"Thermodynamic electromagnetic instrumentation demonstrates quantitative reproducibility under "
        r"probabilistic multidimensional environmental perturbations throughout longitudinal organizational evaluations. "
        r"Methodological interoperability conceptualizations substantiate infrastructural accountability "
        r"requirements across decentralized interdisciplinary telecommunications implementations."
    )
    assert "RD004" in _ids(dense, profile="academic-simple")

    # RD005: Clause overload (4+ commas in >= 14 words)
    clause_heavy = (
        r"\section{Method} The scheduler, which runs locally, although simple, however, "
        r"handles bursty traffic, when configured properly, across nodes."
    )
    assert "RD005" in _ids(clause_heavy)

    # RD006: Semicolon chaining
    semi = r"\section{Results} Method A caught 70\%; method B caught 50\%; neither difference was significant."
    assert "RD006" in _ids(semi)

    # RD007: Parenthetical overload (nested or very long)
    nested_p = r"\section{Setup} The agent (running model A (version 2) without network) edited files."
    assert "RD007" in _ids(nested_p)

    # RD008: Stat dumping (6+ numbers in one sentence)
    stat_dump = (
        r"\section{Results} Method A caught 72\% vs 51\% on set 1, 68\% vs 44\% on set 2, "
        r"and 61\% vs 58\% on set 3."
    )
    assert "RD008" in _ids(stat_dump)


def test_latex_rules_lx001_to_lx004():
    bold_list = r"""\section{Contributions}
\begin{itemize}
  \item \textbf{Speed:} Cuts latency.
  \item \textbf{Memory:} Cuts RAM.
\end{itemize}
"""
    assert "LX001" in _ids(bold_list)

    heavy_list = r"""\section{Details}
Short intro sentence.
\begin{itemize}
  \item First long bullet item describing a complete set of design choices across the whole training pipeline and storage engine.
  \item Second long bullet item describing a complete set of validation steps across the whole evaluation suite and hardware cluster.
  \item Third long bullet item describing a complete set of failure checks across the whole production system and network stack.
  \item Fourth long bullet item describing a complete set of monitoring logs across the whole deployment cluster and backup nodes.
\end{itemize}
"""
    assert "LX002" in _ids(heavy_list)

    # LX003: vague claim without \cite vs with \cite
    assert "LX003" in _ids(r"\section{Intro} Recent studies have shown that caching reduces latency.")
    assert "LX003" not in _ids(r"\section{Intro} Recent studies have shown that caching reduces latency \cite{lee2024}.")

    # LX004: leaked markdown bold and straight quotes in .tex
    assert "LX004" in _ids(r"\section{Intro} We introduce a **novel** scheduler.")
    assert "LX004" in _ids(r'\section{Intro} We evaluate a "fast" cache.')


def test_section_rules_sc001_and_sc002():
    # SC001: Citation inside abstract
    abs_cite = r"""\begin{abstract}
Static batching increases tail latency under bursty workloads \cite{smith2023}. We build a feedback controller that adjusts batch sizes every interval and lowers p99 latency by 31\%. Our tests cover three traffic traces on a single GPU node with minimal overhead. The controller requires no offline training and keeps heap memory bounded through fixed-window cache pruning across every run.
\end{abstract}
"""
    assert "SC001" in _ids(abs_cite)

    # SC002: Conclusion echoing Abstract heavily
    echo_doc = r"""\begin{abstract}
Static batching forces inference servers into severe latency spikes under bursty workloads. Our feedback controller adjusts batch sizes online using measured latency, exponential backoff delays, and stale cache pruning across three synthetic traffic traces on single GPU nodes.
\end{abstract}
\section{Conclusion}
Static batching forces inference servers into severe latency spikes under bursty workloads. Our feedback controller adjusts batch sizes online using measured latency, exponential backoff delays, and stale cache pruning across three synthetic traffic traces on single GPU nodes.
"""
    assert "SC002" in _ids(echo_doc)


def test_code_grounding_cg001(tmp_path: Path):
    code_file = tmp_path / "scheduler.py"
    code_file.write_text(
        "class RealScheduler:\n    def adjust_window(self, x):\n        return x\n",
        encoding="utf-8",
    )

    # Hallucinated symbol in \texttt -> CG001 warning
    bad_tex = r"\section{Methodology} We call \texttt{fake_magic_step()} inside \texttt{RealScheduler}."
    assert "CG001" in _ids(bad_tex, code_paths=[code_file])

    # Real symbols -> clean CG001
    good_tex = r"\section{Methodology} We call \texttt{adjust\_window()} inside \texttt{RealScheduler}."
    assert "CG001" not in _ids(good_tex, code_paths=[code_file])


def test_words_with_a_legitimate_technical_sense_are_not_flagged():
    for text in (
        "High leverage raises default risk.",
        "We compute leverage scores for each row.",
        "The augmented Lagrangian converges.",
        "What kind of function do we need?",
    ):
        assert not _ids(text), text
    assert "AI005" in _ids("We leverage the cache.")
    assert "AC001" in _ids("The system is kind of slow.")


def test_bold_labels_are_allowed_in_description_lists_and_numbered_pairs():
    item = r"\item \textbf{Case A:} The text."
    for env, count, flagged in (("description", 3, False), ("enumerate", 2, False), ("enumerate", 3, True)):
        source = rf"\begin{{{env}}}" + "\n" + (item + "\n") * count + rf"\end{{{env}}}"
        assert ("LX001" in _ids(source)) is flagged, (env, count)
