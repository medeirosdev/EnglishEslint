"""Shared text utilities: sentence splitting, tokenization, syllables, and section classification."""

from __future__ import annotations

import math
import re

from englisheslint.models import Paragraph, Sentence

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
    r"|\([A-Z][A-Za-z-]+(?:\s+(?:et\s+al\.|and\s+[A-Z][A-Za-z-]+))?,?\s+(?:19|20)\d{2}[a-z]?\)"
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


def split_paragraph_into_sentences(
    clean_lines: list[tuple[int, str]],
    raw_lines: list[tuple[int, str]],
    section_title: str,
    is_list_item: bool = False,
) -> Paragraph | None:
    """Split line-mapped paragraph chunks into Sentence objects with exact line spans."""
    if not clean_lines:
        return None

    # Build character-to-line mapping on joined clean text
    joined_parts: list[str] = []
    char_lines: list[int] = []
    for line_no, text in clean_lines:
        piece = text.strip()
        if not piece:
            continue
        if joined_parts:
            joined_parts.append(" ")
            char_lines.append(line_no)
        joined_parts.append(piece)
        char_lines.extend([line_no] * len(piece))

    full_clean = "".join(joined_parts).strip()
    if not full_clean:
        return None

    full_raw = "\n".join(t for _, t in raw_lines)
    raw_by_line = {ln: txt for ln, txt in raw_lines}

    # Find sentence boundary indices
    boundaries: list[int] = []
    n = len(full_clean)
    i = 0
    while i < n:
        ch = full_clean[i]
        if ch in ".!?":
            # Skip ellipsis "..."
            if ch == "." and i + 1 < n and full_clean[i + 1] == ".":
                while i < n and full_clean[i] == ".":
                    i += 1
                continue
            # Skip decimal numbers like 3.14
            if ch == "." and i > 0 and i + 1 < n and full_clean[i - 1].isdigit() and full_clean[i + 1].isdigit():
                i += 1
                continue
            # Must be at end of text or followed by closing quote/bracket + whitespace
            j = i + 1
            while j < n and full_clean[j] in "\"')]}'’”":
                j += 1
            if j == n or full_clean[j].isspace():
                prefix = full_clean[max(0, i - 15) : i + 1]
                if ch == "." and (
                    _ABBREV_CI_RE.search(prefix)
                    or _ABBREV_CS_RE.search(prefix)
                    or _SINGLE_INITIAL_RE.search(prefix)
                ):
                    i += 1
                    continue
                boundaries.append(j)
                i = j
                continue
        i += 1

    if not boundaries or boundaries[-1] < n:
        boundaries.append(n)

    sentences: list[Sentence] = []
    start = 0
    for end in boundaries:
        # Advance start past leading whitespace
        while start < end and full_clean[start].isspace():
            start += 1
        if start >= end:
            start = end
            continue
        seg = full_clean[start:end].strip()
        if not seg:
            start = end
            continue

        start_line = char_lines[min(start, len(char_lines) - 1)]
        end_idx = max(start, min(end - 1, len(char_lines) - 1))
        end_line = char_lines[end_idx]

        # Detect citation strictly within this sentence (via CITETOKEN or inline citation syntax)
        has_cit = (_CITE_TOKEN in seg) or bool(_CITATION_MARKER_RE.search(seg))
        clean_seg = re.sub(r"\s*" + _CITE_TOKEN + r"\s*", " ", seg)
        clean_seg = re.sub(r"\s+([.,;:!?])", r"\1", clean_seg)
        clean_seg = re.sub(r"\s+", " ", clean_seg).strip()

        span_raw = " ".join(
            raw_by_line[ln] for ln in range(start_line, end_line + 1) if ln in raw_by_line
        )

        words = tokenize_words(clean_seg)
        if words:
            sentences.append(
                Sentence(
                    text=clean_seg,
                    raw_text=span_raw,
                    line=start_line,
                    end_line=end_line,
                    words=words,
                    section=section_title,
                    has_citation=has_cit,
                    is_list_item=is_list_item,
                )
            )
        start = end

    if not sentences:
        return None

    clean_para = re.sub(r"\s*" + _CITE_TOKEN + r"\s*", " ", full_clean)
    clean_para = re.sub(r"\s+([.,;:!?])", r"\1", clean_para)
    clean_para = re.sub(r"\s+", " ", clean_para).strip()

    return Paragraph(
        text=clean_para,
        raw_text=full_raw,
        line=clean_lines[0][0],
        end_line=clean_lines[-1][0],
        sentences=sentences,
        section=section_title,
        is_list_item=is_list_item,
    )
