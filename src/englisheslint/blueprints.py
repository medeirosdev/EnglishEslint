"""Human-readable academic writing blueprints and LaTeX skeletons."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Blueprint:
    key: str
    title: str
    audience: str
    guide_markdown: str
    latex_skeleton: str


BLUEPRINTS: dict[str, Blueprint] = {
    "imrad": Blueprint(
        key="imrad",
        title="IMRaD Research Article (Clear Academic Standard)",
        audience="Journal papers, course research articles, graduate term papers",
        guide_markdown="""# Blueprint: IMRaD Research Article (Human-Readable Style)

## Core Writing Laws
1. **Lead with the problem, not history.** Never start with "In today's rapidly evolving world".
2. **One idea per paragraph.** Open each paragraph with its claim, then prove or explain it.
3. **Prefer verbs over zombie nouns.** Write "we evaluated X", not "we conducted an evaluation of X".
4. **Vary sentence length.** Mix short anchor sentences (8-12 words) with explanations (18-24 words).
5. **No bold-lead bullet lists for arguments.** Write connected academic paragraphs.

## Section Plan
- **Abstract (150-220 words, no citations):**
  1. One sentence stating the concrete problem.
  2. One sentence stating why existing solutions fall short.
  3. One or two sentences explaining your method.
  4. One or two sentences with exact quantitative results.
- **1. Introduction (3-5 paragraphs):**
  - P1: Specific problem and why it matters (with real numbers or citations).
  - P2: Gap in prior work (cite specific papers, never "recent studies show").
  - P3: Your approach and key insight in plain English.
  - P4: Summary of concrete contributions and results.
- **2. Related Work:** Group by approach/trade-off, not a laundry list of "Author A did X. Author B did Y."
- **3. Methodology:** Explain the system step by step, linking directly to real code symbols (`\\texttt{...}`) and equations. State *why* each design choice was made.
- **4. Experiments & Results:** Dataset/setup first, then metrics, then direct answers to your research questions. Report numbers instead of hype adjectives.
- **5. Discussion & Limitations:** State where the method fails or slows down. Honest limitations sound human and build trust.
- **6. Conclusion (1-2 short paragraphs):** Do not copy-paste the Abstract. Synthesize the takeaway and name 1-2 specific open problems.
""",
        latex_skeleton=r"""\documentclass[11pt,a4paper]{article}
\usepackage[utf8]{inputenc}
\usepackage[T1]{fontenc}
\usepackage{amsmath,amssymb}
\usepackage{graphicx}
\usepackage{booktabs}
\usepackage{hyperref}

\title{Clear, Specific Title Describing Your Method and Problem}
\author{Author Name \\ Department, University}
\date{\today}

\begin{document}
\maketitle

\begin{abstract}
% 4-6 crisp sentences (150-220 words). No citations. No generic openers.
% 1) Concrete problem. 2) Gap in existing methods. 3) Your method. 4) Quantified result.
\end{abstract}

\section{Introduction}
% Paragraph 1: State the exact problem and its measurable cost. Cite concrete work.
% Paragraph 2: Explain the specific gap left by prior approaches.
% Paragraph 3: Summarize your method and main quantitative findings.

\section{Related Work}
% Organize by research theme or trade-off rather than paper-by-paper summaries.

\section{Methodology}
% Describe data flow, algorithm design, and real code components (\texttt{...}).
% Explain why each design choice is needed.

\section{Experiments and Results}
% State datasets, hardware, baselines, and metrics first.
% Report exact numbers and comparisons without promotional adjectives.

\section{Discussion and Limitations}
% Analyze error cases, trade-offs, and constraints of your study.

\section{Conclusion}
% Synthesize the key takeaway (without repeating the Abstract) and list 1-2 concrete next steps.

\bibliographystyle{plain}
\bibliography{references}
\end{document}
""",
    ),
    "ieee": Blueprint(
        key="ieee",
        title="IEEE Conference Paper (Two-Column Technical)",
        audience="Computer science, electrical engineering, systems & AI conferences",
        guide_markdown="""# Blueprint: IEEE Conference Paper

## Structural Rules
- Keep sentences tight (target 14-24 words) so two-column layout remains scannable.
- **Abstract:** <= 200 words, zero citations, end with your strongest measured improvement.
- **Introduction:** End with an explicit, concise statement of 2-3 verifiable contributions (avoid empty buzzwords like "robust, scalable, and efficient").
- **System Design / Implementation:** Tie prose directly to architecture components, data structures, and source functions (`--code ./src`).
- **Evaluation:** Structure around 2-4 concrete research questions (RQ1, RQ2, ...). Every claim must point to a figure, table, or metric.
- **Conclusion:** <= 150 words; state takeaway + 1 limitation + 1 next step.
""",
        latex_skeleton=r"""\documentclass[conference]{IEEEtran}
\usepackage{cite}
\usepackage{amsmath,amssymb}
\usepackage{graphicx}
\usepackage{booktabs}

\title{Concise Technical Title of the System or Method}
\author{\IEEEauthorblockN{Author Name}
\IEEEauthorblockA{Department, University \\ Email: author@university.edu}}

\begin{document}
\maketitle

\begin{abstract}
% <= 200 words, self-contained, zero citations.
% Problem -> Gap -> Method -> Measured result.
\end{abstract}

\section{Introduction}
% Lead with the concrete systems or algorithmic bottleneck.
% State the research gap and summarize your exact contributions.

\section{Background and Related Work}
% Compare directly against the closest baselines.

\section{System Design}
% Explain architecture and implementation with real symbol names (\texttt{...}).

\section{Evaluation}
% Experimental setup, baselines, and answers to RQ1--RQ3 backed by numbers.

\section{Threats to Validity}
% Be candid about dataset scope, hardware bounds, or edge cases.

\section{Conclusion}
% Concise synthesis and concrete follow-up work.

\bibliographystyle{IEEEtran}
\bibliography{references}
\end{document}
""",
    ),
    "lab-report": Blueprint(
        key="lab-report",
        title="University Lab / Technical Experiment Report",
        audience="Undergraduate and graduate lab reports, programming & engineering assignments",
        guide_markdown="""# Blueprint: University Lab / Experiment Report

## Core Rules (Profile: `report-tech` or `academic-simple`)
- **Be direct and factual.** Professors grade clarity, reproducibility, and honest error analysis — not inflated vocabulary.
- **Objective (1 short paragraph):** What you built or tested, and which hypothesis or requirement you verified.
- **Setup & Implementation:** Exact environment, parameters, and key functions/modules from your code (`--code`).
- **Procedure:** Short chronological steps explaining what you actually ran.
- **Results:** Present tables/plots first, then explain the trend in 1-2 plain paragraphs with units and error bounds.
- **Error Analysis & Discussion:** Explain discrepancies between expected and measured values.
- **Conclusion:** 3-4 sentences directly answering whether the objective was met.
""",
        latex_skeleton=r"""\documentclass[11pt,a4paper]{article}
\usepackage[utf8]{inputenc}
\usepackage[T1]{fontenc}
\usepackage{amsmath}
\usepackage{graphicx}
\usepackage{booktabs}

\title{Lab Report: Experiment Title}
\author{Student Name (ID) \\ Course Name --- University}
\date{\today}

\begin{document}
\maketitle

\section{Objective}
% State in 2-4 plain sentences what this experiment tests or implements.

\section{Setup and Implementation}
% Hardware, software versions, key parameters, and main source modules (\texttt{...}).

\section{Procedure}
% Concise description of how measurements or benchmarks were collected.

\section{Results}
% Present measured values with units and compare against expected or baseline values.

\section{Discussion and Error Analysis}
% Explain unexpected behavior, noise sources, or implementation bottlenecks.

\section{Conclusion}
% Directly answer the objective in 3-4 sentences.

\end{document}
""",
    ),
    "literature-review": Blueprint(
        key="literature-review",
        title="Literature Review / Survey Paper",
        audience="Graduate seminars, thesis Chapter 2, survey articles",
        guide_markdown="""# Blueprint: Literature Review (Synthesis, Not Summaries)

## Core Rules
- **Synthesize by theme, never author-by-author.** Group papers by mechanism, assumption, or trade-off.
- **Every literature claim must have a `\\cite{...}`.** Never write "Many researchers have shown" without citing them.
- **Compare explicitly:** Explain *where* Method A beats Method B and *under what assumption* it breaks.
- **End with a sharp research gap:** Connect the survey directly to an unanswered question.
""",
        latex_skeleton=r"""\documentclass[11pt,a4paper]{article}
\usepackage[utf8]{inputenc}
\usepackage[T1]{fontenc}
\usepackage{booktabs}
\usepackage{hyperref}

\title{A Structured Review of Topic X}
\author{Author Name \\ University}
\date{\today}

\begin{document}
\maketitle

\begin{abstract}
% Scope of the review, selection criteria, main taxonomy, and key open gap.
\end{abstract}

\section{Introduction and Scope}
% Define the research question and inclusion boundaries of this review.

\section{Taxonomy of Existing Approaches}
% Organize the literature into 2-4 clear categories based on mechanism or trade-off.

\section{Comparative Analysis}
% Contrast strengths, assumptions, and failure modes across categories with explicit \cite{...}.

\section{Open Problems and Research Gaps}
% Name 2-3 specific, testable gaps left unresolved by current literature.

\section{Conclusion}
% Short synthesis of what is settled and what remains open.

\bibliographystyle{plain}
\bibliography{references}
\end{document}
""",
    ),
    "thesis-chapter": Blueprint(
        key="thesis-chapter",
        title="Thesis / TCC Chapter",
        audience="Undergraduate capstone (TCC), Master's, and PhD thesis chapters",
        guide_markdown="""# Blueprint: Thesis / TCC Chapter

## Core Rules
- Open the chapter with a 1-paragraph roadmap telling the reader what question this chapter answers.
- Keep paragraphs focused (70-130 words) so long chapters remain readable.
- Avoid repetitive transitions ("Furthermore", "Moreover") across consecutive paragraphs; use clear topic sentences instead.
- Close with a short **Chapter Summary** connecting directly to the next chapter.
""",
        latex_skeleton=r"""\chapter{Chapter Title}
\label{ch:example}

% 1-paragraph roadmap: what this chapter covers and how it supports the thesis goal.

\section{Problem Context}
% Concrete framing connected to the previous chapter.

\section{Proposed Method}
% Step-by-step explanation grounded in equations and real code modules (\texttt{...}).

\section{Experimental Validation}
% Setup, metrics, comparisons, and error analysis.

\section{Chapter Summary}
% 1 short paragraph summarizing findings and bridging to the next chapter.
""",
    ),
}


def get_blueprint(name: str) -> Blueprint:
    if name not in BLUEPRINTS:
        valid = ", ".join(sorted(BLUEPRINTS))
        raise ValueError(f"Unknown blueprint '{name}'. Available blueprints: {valid}")
    return BLUEPRINTS[name]
