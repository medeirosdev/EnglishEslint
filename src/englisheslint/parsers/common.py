"""Shared text utilities: sentence splitting, tokenization, syllables, and section classification."""

from __future__ import annotations

import math
import re

from englisheslint.models import Paragraph, Sentence
from englisheslint.source import LineIndex

# Case-insensitive academic abbreviations that should NOT terminate a sentence.
_ABBREVS_CI = (
    r"e\.g",
    r"i\.e",
    r"et\s+al",
    r"etc",
    r"vs",
    r"cf",
    r"ca",
    r"approx",
    r"fig",
    r"figs",
    r"tab",
    r"eq",
    r"eqs",
    r"sec",
    r"secs",
    r"ch",
    r"ref",
    r"refs",
    r"vol",
    r"no",
    r"pp",
    r"dept",
    r"univ",
    r"proc",
    r"conf",
    r"trans",
    r"al",
)

# Case-sensitive titles/months so units like "25 ms." still end sentences properly.
_ABBREVS_CS = (
    r"Dr",
    r"Prof",
    r"Mr",
    r"Mrs",
    r"Ms",
    r"St",
    r"Jan",
    r"Feb",
    r"Mar",
    r"Apr",
    r"Jun",
    r"Jul",
    r"Aug",
    r"Sep",
    r"Sept",
    r"Oct",
    r"Nov",
    r"Dec",
    r"Inc",
    r"Ltd",
    r"Corp",
)

_ABBREV_CI_RE = re.compile(r"\b(?:" + "|".join(_ABBREVS_CI) + r")\.$", re.IGNORECASE)
_ABBREV_CS_RE = re.compile(r"\b(?:" + "|".join(_ABBREVS_CS) + r")\.$")
_SINGLE_INITIAL_RE = re.compile(r"\b[A-Z]\.$")
_WORD_RE = re.compile(r"[A-Za-z]+(?:['’-][A-Za-z]+)*|\d+(?:\.\d+)?")
_ALPHA_WORD_RE = re.compile(r"[A-Za-z]+")
_CITATION_MARKER_RE = re.compile(
    r"\\(?:cite|citep|citet|parencite|textcite|autocite|footcite|citeauthor|citeyear)\*?(?:\[[^\]]*\])*\{[^}]+\}"
    r"|\[\d+(?:\s*[-,–]\s*\d+)*\]"
)
# Author-date citations typed by hand: (Smith and Lee, 2010; Wu et al. 2012, p. 3), and the year in "Smith (2010)"
_YEAR = r"(?:1[6-9]|20)\d{2}[a-z]?"
_MONTHS = r"(?:January|February|March|April|May|June|July|August|September|October|November|December)"
_AUTHOR_DATE_RE = re.compile(
    rf"\((?!(?:\w+ )?{_MONTHS}\b)(?=[^()]*[A-ZÀ-Ý])[^()]{{2,400}}?[\w.\]],?\s\[?(?:{_YEAR}(?![\d%])|in press|forthcoming)"
    rf"(?:\s*[,;:/–-][^()]*)?\]?\)"
    rf"|(?<=[\w.’'])\s?\({_YEAR}(?:\s*[,;/–-]\s*{_YEAR})*(?:\s*[,:]\s*(?:pp?\.)?\s*\d+(?:[–-]\d+)?)?\)"
)
_MATH_TOKEN = "MATHTOKEN"
_CITE_TOKEN = "CITETOKEN"


def classify_section_kind(title: str) -> str:
    t = title.lower().strip()
    if "abstract" in t:
        return "abstract"
    if any(k in t for k in ("introduction", "overview", "motivation", "background")):
        return "introduction"
    if any(k in t for k in ("related work", "literature", "prior work", "state of the art", "previous work")):
        return "related_work"
    if any(
        k in t
        for k in (
            "method",
            "methodology",
            "approach",
            "architecture",
            "implementation",
            "design",
            "system",
            "algorithm",
            "experimental setup",
            "materials",
            "model",
        )
    ):
        return "methodology"
    if any(k in t for k in ("result", "evaluation", "experiment", "benchmark", "performance", "finding")):
        return "results"
    if any(k in t for k in ("discussion", "limitation", "threat", "ablation", "analysis")):
        return "discussion"
    if any(k in t for k in ("conclusion", "concluding", "future work", "summary", "final remarks")):
        return "conclusion"
    return "body"


def tokenize_words(text: str) -> list[str]:
    """Extract readable words (excluding internal math/cite placeholders)."""
    tokens = _WORD_RE.findall(text)
    return [t for t in tokens if t not in (_MATH_TOKEN, _CITE_TOKEN)]


def count_syllables(word: str) -> int:
    """Estimate English syllable count for Flesch-Kincaid readability."""
    w = re.sub(r"[^a-z]", "", word.lower())
    if not w:
        return 0
    if len(w) <= 3:
        return 1
    # Remove silent trailing e (except -le after consonant)
    if w.endswith("e") and not (w.endswith("le") and len(w) > 2 and w[-3] not in "aeiouy"):
        w = w[:-1]
    groups = re.findall(r"[aeiouy]+", w)
    count = len(groups)
    # Adjustments for common suffixes
    if w.endswith(("ed", "es")) and count > 1 and not w.endswith(("ted", "ded", "ses", "zes", "ches", "shes")):
        count -= 1
    return max(1, count)


def flesch_kincaid_grade(sentences: list[Sentence]) -> float:
    """Compute Flesch-Kincaid Grade Level for a collection of sentences."""
    if not sentences:
        return 0.0
    total_words = 0
    total_syllables = 0
    valid_sentences = 0
    for s in sentences:
        alpha_words = [w for w in s.words if _ALPHA_WORD_RE.search(w)]
        if not alpha_words:
            continue
        valid_sentences += 1
        total_words += len(alpha_words)
        total_syllables += sum(count_syllables(w) for w in alpha_words)
    if valid_sentences == 0 or total_words == 0:
        return 0.0
    grade = 0.39 * (total_words / valid_sentences) + 11.8 * (total_syllables / total_words) - 15.59
    return max(0.0, grade)


def sentence_length_stats(sentences: list[Sentence]) -> tuple[float, float]:
    """Return (mean, std_dev) of sentence word counts."""
    lengths = [s.word_count for s in sentences if s.word_count > 0]
    if not lengths:
        return 0.0, 0.0
    mean = sum(lengths) / len(lengths)
    if len(lengths) < 2:
        return mean, 0.0
    variance = sum((x - mean) ** 2 for x in lengths) / len(lengths)
    return mean, math.sqrt(variance)


class MappedText:
    """Text whose every character remembers its offset in the original source."""

    __slots__ = ("text", "offs")

    def __init__(self, text: str = "", offs: list[int] | None = None) -> None:
        self.text = text
        self.offs = offs if offs is not None else []

    @classmethod
    def from_source(cls, source: str, start: int, end: int) -> MappedText:
        return cls(source[start:end], list(range(start, end)))

    def slice(self, start: int, end: int) -> MappedText:
        return MappedText(self.text[start:end], self.offs[start:end])

    def strip(self) -> MappedText:
        start = len(self.text) - len(self.text.lstrip())
        return self.slice(start, max(start, len(self.text.rstrip())))

    def sub(self, regex: re.Pattern, repl: str | int) -> MappedText:
        """Replace matches with a literal string, or with the capture group numbered ``repl``."""
        parts: list[str] = []
        offs: list[int] = []
        last = 0
        for m in regex.finditer(self.text):
            if m.end() == m.start():
                continue
            parts.append(self.text[last : m.start()])
            offs.extend(self.offs[last : m.start()])
            if isinstance(repl, int):
                a, b = m.span(repl)
                parts.append(self.text[a:b] if a >= 0 else "")
                offs.extend(self.offs[a:b] if a >= 0 else [])
            else:
                parts.append(repl)
                offs.extend([self.offs[m.start()]] * len(repl))
            last = m.end()
        parts.append(self.text[last:])
        offs.extend(self.offs[last:])
        return MappedText("".join(parts), offs)


_WS_RE = re.compile(r"\s+")
_CITE_RE = re.compile(_CITE_TOKEN)
_SPACE_BEFORE_PUNCT_RE = re.compile(r"\s+([.,;:!?])")
# A citation glued to the full stop ("... gains.\cite{x}") belongs to the sentence that just ended.
_TRAILING_RE = re.compile(r"(?:[\"')\]}’”]|" + _CITE_TOKEN + r")*")


def _drop_citations(mapped: MappedText) -> MappedText:
    return mapped.sub(_CITE_RE, "").sub(_WS_RE, " ").sub(_SPACE_BEFORE_PUNCT_RE, 1).strip()


def _sentence_boundaries(text: str) -> list[int]:
    boundaries: list[int] = []
    n = len(text)
    i = 0
    while i < n:
        ch = text[i]
        if ch not in ".!?":
            i += 1
            continue
        # Skip ellipsis "..."
        if ch == "." and i + 1 < n and text[i + 1] == ".":
            while i < n and text[i] == ".":
                i += 1
            continue
        j = _TRAILING_RE.match(text, i + 1).end()
        if j < n and not text[j].isspace():
            i += 1
            continue
        prefix = text[max(0, i - 15) : i + 1]
        if ch == "." and (
            _ABBREV_CI_RE.search(prefix) or _ABBREV_CS_RE.search(prefix) or _SINGLE_INITIAL_RE.search(prefix)
        ):
            i += 1
            continue
        boundaries.append(j)
        i = j
    if not boundaries or boundaries[-1] < n:
        boundaries.append(n)
    return boundaries


def build_paragraph(
    mapped: MappedText,
    source: str,
    lines: LineIndex,
    section_title: str,
    kind: str = "prose",
) -> Paragraph | None:
    """Split mapped prose into Sentence objects with exact source positions."""
    mapped = mapped.sub(_WS_RE, " ").strip()
    if not mapped.text:
        return None
    mapped = mapped.sub(_AUTHOR_DATE_RE, " " + _CITE_TOKEN)

    sentences: list[Sentence] = []
    start = 0
    for end in _sentence_boundaries(mapped.text):
        segment = mapped.slice(start, end).strip()
        start = end
        has_citation = _CITE_TOKEN in segment.text or bool(_CITATION_MARKER_RE.search(segment.text))
        clean = _drop_citations(segment)
        words = tokenize_words(clean.text)
        if not words:
            if has_citation and sentences:
                sentences[-1].has_citation = True
            continue
        first, last = clean.offs[0], max(clean.offs)
        sentences.append(
            Sentence(
                text=clean.text,
                raw_text=source[first : last + 1],
                line=lines.line_at(first),
                end_line=lines.line_at(last),
                words=words,
                section=section_title,
                has_citation=has_citation,
                kind=kind,
                offsets=clean.offs,
            )
        )

    if not sentences:
        return None
    return Paragraph(
        text=_drop_citations(mapped).text,
        raw_text=source[mapped.offs[0] : max(mapped.offs) + 1],
        line=sentences[0].line,
        end_line=sentences[-1].end_line,
        sentences=sentences,
        section=section_title,
        kind=kind,
    )
