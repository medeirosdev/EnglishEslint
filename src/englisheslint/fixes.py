"""Automatic fixes, limited to replacements that keep both meaning and grammar."""

from __future__ import annotations

import difflib

from englisheslint.models import Fix, Issue, LintReport, Sentence
from englisheslint.source import SourceFile, write_source

# phrase -> replacement, valid in every context the phrase can appear in
SAFE_REPLACEMENTS: dict[str, str] = {
    "due to the fact that": "because",
    "owing to the fact that": "because",
    "in spite of the fact that": "although",
    "in order to": "to",
    "at this point in time": "now",
    "at the present time": "now",
    "in the event that": "if",
    "has the ability to": "can",
    "utilize": "use",
    "utilizes": "uses",
    "utilized": "used",
    "utilizing": "using",
    "elucidate": "explain",
    "elucidates": "explains",
    "elucidated": "explained",
    "elucidating": "explaining",
    "necessitate": "require",
    "necessitates": "requires",
    "necessitated": "required",
    "necessitating": "requiring",
    "conduct an analysis of": "analyze",
    "perform an analysis of": "analyze",
    "carry out an analysis of": "analyze",
    "conduct an evaluation of": "evaluate",
    "perform an evaluation of": "evaluate",
    "carry out an evaluation of": "evaluate",
    "conduct an investigation of": "investigate",
    "conduct an investigation into": "investigate",
    "carry out an investigation of": "investigate",
    "perform a comparison of": "compare",
    "conduct a comparison of": "compare",
    "make a comparison of": "compare",
    "provide an explanation of": "explain",
    "provide a description of": "describe",
    "perform the implementation of": "implement",
    "carry out the implementation of": "implement",
    "perform a validation of": "validate",
    "make use of": "use",
    "don't": "do not",
    "doesn't": "does not",
    "didn't": "did not",
    "won't": "will not",
    "wouldn't": "would not",
    "can't": "cannot",
    "couldn't": "could not",
    "shouldn't": "should not",
    "isn't": "is not",
    "aren't": "are not",
    "wasn't": "was not",
    "weren't": "were not",
    "haven't": "have not",
    "hasn't": "has not",
    "hadn't": "had not",
    "we're": "we are",
    "they're": "they are",
    "you're": "you are",
    "we've": "we have",
    "they've": "they have",
    "we'll": "we will",
    "they'll": "they will",
}

# Openers that can be deleted when they start a sentence.
REMOVABLE_OPENERS = frozenset(
    {
        "it is worth noting that",
        "it is important to note that",
        "it is important to highlight that",
        "it is crucial to note that",
        "it should be noted that",
        "it is interesting to note that",
    }
)


def _inside_quotes(text: str, position: int) -> bool:
    return text.count('"', 0, position) % 2 == 1 or text.count("“", 0, position) > text.count("”", 0, position)


def suggest_fix(sentence: Sentence, start: int, end: int, source: str) -> Fix | None:
    """Build a fix for ``sentence.text[start:end]``, or None when no safe one exists."""
    matched = sentence.text[start:end]
    key = " ".join(matched.lower().replace("’", "'").split())
    if not sentence.offsets or _inside_quotes(sentence.text, start):
        return None
    src_start, src_end = sentence.offsets[start], sentence.offsets[end - 1] + 1
    # Markup or comments inside the phrase would be lost, so require a literal match in the source.
    if " ".join(source[src_start:src_end].split()) != " ".join(matched.split()):
        return None

    if key in REMOVABLE_OPENERS:
        follow = end + 1
        if start != 0 or follow >= len(sentence.text) or not sentence.text[follow].isalpha():
            return None
        next_offset = sentence.offsets[follow]
        gap = source[src_end:next_offset]
        if gap.strip() or source[next_offset] != sentence.text[follow]:
            return None
        return Fix(src_start, next_offset + 1, source[next_offset].upper())

    replacement = SAFE_REPLACEMENTS.get(key)
    if replacement is None:
        return None
    if matched[0].isupper():
        replacement = replacement[0].upper() + replacement[1:]
    return Fix(src_start, src_end, replacement)


def _apply(text: str, fixes: list[Fix]) -> tuple[str, int]:
    applied = 0
    limit = len(text) + 1
    for fix in sorted(fixes, key=lambda f: (f.start, f.end), reverse=True):
        if fix.end > limit:
            continue  # overlaps a fix that was already applied
        text = text[: fix.start] + fix.replacement + text[fix.end :]
        limit = fix.start
        applied += 1
    return text, applied


def fix_reports(reports: list[LintReport], dry_run: bool = False) -> tuple[int, str, list[str]]:
    """Apply every available fix. Returns (number applied, unified diff, warnings)."""
    pending: dict[str, tuple[SourceFile, dict[tuple[int, int], Fix]]] = {}
    for report in reports:
        sources = {f.path: f for f in report.files}
        for issue in report.issues:
            source = sources.get(issue.path or report.path)
            if issue.fix is not None and source is not None:
                fixes = pending.setdefault(source.path, (source, {}))[1]
                fixes[(issue.fix.start, issue.fix.end)] = issue.fix

    total = 0
    diffs: list[str] = []
    warnings: list[str] = []
    for path, (source, fixes) in sorted(pending.items()):
        if not source.writable:
            warnings.append(f"{path}: mixed line endings, not fixed")
            continue
        new_text, applied = _apply(source.text, list(fixes.values()))
        total += applied
        diffs.extend(
            line if line.endswith("\n") else line + "\n"
            for line in difflib.unified_diff(
                source.text.splitlines(keepends=True), new_text.splitlines(keepends=True), path, path
            )
        )
        if not dry_run:
            write_source(source, new_text)
    return total, "".join(diffs), warnings


def fixable_count(issues: list[Issue]) -> int:
    return sum(1 for issue in issues if issue.fix is not None)
