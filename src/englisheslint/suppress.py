"""Inline suppression comments.

LaTeX:     % englisheslint-disable-next-line AI001 RD001 -- quoted from the interview
Markdown:  <!-- englisheslint-disable AI001 --> ... <!-- englisheslint-enable AI001 -->

Without rule IDs a comment applies to every rule. Text after ``--`` is a free-form reason.
"""

from __future__ import annotations

import re

from englisheslint.models import Document, Issue

_ALL = "*"
_KIND = r"englisheslint-(disable-next-line|disable-line|disable|enable)(?![\w-])"
_LATEX_RE = re.compile(r"(?<!\\)%+\s*" + _KIND + r"([^\n]*)")
_HTML_RE = re.compile(r"<!--\s*" + _KIND + r"((?:(?!-->)[^\n])*)-->")
_RULE_ID_RE = re.compile(r"[A-Za-z]{2}\d{3}")


def _parse_ids(rest: str) -> tuple[set[str], list[str]]:
    """Return (rule IDs, unrecognised words). An empty ID set means every rule."""
    words = [w for w in re.split(r"[\s,]+", rest.split("--", 1)[0]) if w]
    ids = {w.upper() for w in words if _RULE_ID_RE.fullmatch(w)}
    return ids, [w for w in words if not _RULE_ID_RE.fullmatch(w)]


def find_suppressions(doc: Document, known_rules: set[str]) -> dict[int, set[str]]:
    """Map each line number to the rule IDs disabled there ("*" for all)."""
    pattern = _LATEX_RE if doc.doc_format == "latex" else _HTML_RE
    if "englisheslint-" not in doc.raw_text:
        return {}
    result: dict[int, set[str]] = {}
    open_rules: dict[int, set[str]] = {}  # per file, so that a chapter cannot silence the next one
    reenabled: dict[int, set[str]] = {}
    next_line: set[str] = set()
    in_fence = False

    for number, line in enumerate(doc.lines, start=1):
        if doc.doc_format != "latex" and re.match(r"\s*(?:```|~~~)", line):
            in_fence = not in_fence
        file_idx = doc.line_map[number - 1][0] if doc.line_map else 0
        active = open_rules.setdefault(file_idx, set())
        exceptions = reenabled.setdefault(file_idx, set())
        here: set[str] = set(active)
        found = False

        for m in pattern.finditer(line) if not in_fence else ():
            found = True
            ids, unknown = _parse_ids(m.group(2))
            unknown += sorted(ids - known_rules)
            ids &= known_rules
            if unknown:
                doc.warnings.append(
                    f"{doc.path}:{number}: unknown rule in englisheslint comment: {', '.join(unknown)}"
                )
                if not ids:
                    continue  # never let a typo turn into "disable everything"
            ids = ids or {_ALL}
            kind = m.group(1)
            if kind == "disable-next-line":
                next_line |= ids
            elif kind == "disable-line":
                here |= ids
            elif kind == "disable":
                active |= ids
                exceptions -= ids
                if _ALL in ids:
                    exceptions.clear()
                here |= ids
            elif _ALL in ids:
                active.clear()
                exceptions.clear()
            else:
                active -= ids
                if _ALL in active:
                    exceptions |= ids

        only_comment = found and not pattern.sub("", line).strip(" \t%")
        if next_line and not only_comment and line.strip():
            here |= next_line
            next_line = set()
        if _ALL in here and _ALL in active and exceptions:
            here = (known_rules - exceptions) | (here - {_ALL})
        if here:
            result[number] = here
    return result


def is_suppressed(issue: Issue, suppressions: dict[int, set[str]]) -> bool:
    rules = suppressions.get(issue.line)
    return bool(rules) and (_ALL in rules or issue.rule_id in rules)
