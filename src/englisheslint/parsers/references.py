"""Collects labels, references, floats, and citations from LaTeX source for the cross-reference rules."""

from __future__ import annotations

import re
from pathlib import Path

from englisheslint.models import FloatEnv, LatexReferences
from englisheslint.parsers.latex import _group_end
from englisheslint.source import SourceError, blank_comments, read_source

_VERBATIM_RE = re.compile(
    r"\\begin\{(verbatim\*?|Verbatim|lstlisting|minted|comment)\}(?P<options>\[[^\]]*\])?[\s\S]*?\\end\{\1\}"
    r"|\\(?:verb|lstinline)\*?([^A-Za-z\s*{\[])[^\n]*?\3"
)
_REF_COMMANDS = (
    r"ref|eqref|autoref|cref|Cref|cpageref|labelcref|crefrange|Crefrange|pageref|nameref|vref|Vref|vpageref|"
    r"subref|subeqref|autopageref|fref|Fref|sref|Sref|figref|tabref|secref|thmref|lemref|hyperref"
)
_LABEL_RE = re.compile(r"\\label\s*\{([^{}]*)\}")
_OPTION_LABEL_RE = re.compile(r"[\[,]\s*label\s*=\s*\{?\s*([\w:.+/-]+)\s*[,}\]]")
_REF_RE = re.compile(r"\\(" + _REF_COMMANDS + r")\*?\s*(?:\[([^\]]*)\]\s*)?((?:\{[^{}]*\})*)")
_GROUP_RE = re.compile(r"\{([^{}]*)\}")
_CITE_RE = re.compile(r"\\(?!nocite|citestyle|setcitestyle)([A-Za-z]*[cC]ite[A-Za-z]*)\*?\s*(?:\[[^\]]*\]\s*)*\{([^{}]*)\}")
_MACRO_RE = re.compile(
    r"\\(?:(?:re)?newcommand|providecommand|DeclareRobustCommand)\*?\s*\{?\s*\\([A-Za-z]+)\s*\}?\s*"
    r"(?:\[\d\]\s*(?:\[[^\]]*\]\s*)?)?(?=\{)|\\(?:def|gdef)\s*\\([A-Za-z]+)\s*(?:#\d)*\s*(?=\{)"
)
_TEMPLATE_RE = re.compile(r"\\(label|(?:" + _REF_COMMANDS + r"))\*?\s*\{([^{}#]*)#(\d)([^{}#]*)\}")
_FLOAT_RE = re.compile(r"\\begin\{((?:figure|table|wrapfigure|wraptable|sidewaysfigure|sidewaystable)\*?)\}")
_BIB_FILE_RE = re.compile(r"\\(?:bibliography|addbibresource)\s*(?:\[[^\]]*\]\s*)?\{([^{}]*)\}")
_BIB_ENTRY_RE = re.compile(r"@(?!string|preamble|comment)[A-Za-z]+\s*[{(]\s*([^,\s{}()]+)\s*,", re.IGNORECASE)
_BIB_ALIAS_RE = re.compile(r"\bids\s*=\s*\{([^{}]*)\}", re.IGNORECASE)
_BIBITEM_RE = re.compile(r"\\bibitem(?![A-Za-z])\s*")
_BIB_ENV_RE = re.compile(r"\\begin\{thebibliography\}[\s\S]*?\\end\{thebibliography\}")
_BBL_ENTRY_RE = re.compile(r"\\entry\{([^{}]+)\}")
_FILECONTENTS_RE = re.compile(r"\\begin\{(filecontents\*?)\}[\s\S]*?\\end\{\1\}")


def _brace_end(src: str, start: int) -> int:
    depth = 0
    for i in range(start, len(src)):
        if src[i] == "{" and src[i - 1] != "\\":
            depth += 1
        elif src[i] == "}" and src[i - 1] != "\\":
            depth -= 1
            if depth == 0:
                return i + 1
    return len(src)


def _bibitem_keys(text: str) -> set[str]:
    """Read \\bibitem keys. The optional label may nest braces to any depth."""
    keys = set()
    for m in _BIBITEM_RE.finditer(text):
        i = m.end()
        if text.startswith("[", i):
            i = _group_end(text, i, len(text))
            if i == -1:
                continue
        key = re.compile(r"[\s%]*\{([^{}]*)\}").match(text, i)
        if key:
            keys.add(key.group(1).strip().lower())
    return keys


def _bib_keys(raw: str, path: Path) -> tuple[set[str] | None, list[str]]:
    """Return every known citation key, or None when a bibliography cannot be read completely."""
    keys = _bibitem_keys(raw)
    for block in _FILECONTENTS_RE.finditer(raw):
        keys.update(k.lower() for k in _BIB_ENTRY_RE.findall(block.group(0)))
    embedded = set(re.findall(r"\\begin\{filecontents\*?\}(?:\[[^\]]*\])?\{([^{}]+)\}", raw))

    names = [n.strip() for m in _BIB_FILE_RE.finditer(blank_comments(raw)) for n in m.group(1).split(",") if n.strip()]
    missing: list[str] = []
    for name in names:
        file_name = name if name.lower().endswith(".bib") else f"{name}.bib"
        if file_name in embedded or name in embedded:
            continue
        try:
            text = read_source(path.parent / file_name).text
        except SourceError:
            missing.append(file_name)
            continue
        keys.update(k.lower() for k in _BIB_ENTRY_RE.findall(text))
        for alias in _BIB_ALIAS_RE.findall(text):
            keys.update(k.strip().lower() for k in alias.split(","))
    if missing:
        # The compiled bibliography holds every key that BibTeX or Biber could resolve
        try:
            text = read_source(path.with_suffix(".bbl")).text
        except SourceError:
            return None, missing
        keys |= _bibitem_keys(text)
        keys.update(k.strip().lower() for k in _BBL_ENTRY_RE.findall(text))
    if not keys:
        return None, missing
    return keys, []


def collect_references(raw: str, path: str, complete: bool, read_bibliography: bool) -> LatexReferences | None:
    """Gather cross-reference data. Returns None for fragments, whose labels may be defined elsewhere."""
    body = re.search(r"\\begin\{document\}", blank_comments(raw))
    if not complete or not body:
        return None

    src = blank_comments(raw)
    option_labels = [
        (m.group(1), v.start("options") + m.start(1))
        for v in _VERBATIM_RE.finditer(src)
        if v.group("options")
        for m in _OPTION_LABEL_RE.finditer(v.group("options"))
    ]
    for pattern in (_VERBATIM_RE, _BIB_ENV_RE):
        src = pattern.sub(lambda m: re.sub(r"[^\n]", "\x00", m.group(0)), src)

    # Macros such as \newcommand{\figref}[1]{Fig.~\ref{fig:#1}} define labels or references of their own
    templates: dict[str, list[tuple[bool, str, int, str]]] = {}
    blanked = list(src)
    for m in _MACRO_RE.finditer(src):
        stop = _brace_end(src, m.end())
        found = [
            (t.group(1) == "label", t.group(2), int(t.group(3)), t.group(4))
            for t in _TEMPLATE_RE.finditer(src, m.end(), stop)
        ]
        if found:
            templates[m.group(1) or m.group(2)] = found
        blanked[m.start() : stop] = ["\x00"] * (stop - m.start())
    src = "".join(blanked)

    refs = LatexReferences(external="\\externaldocument" in src or "\\externalcitedocument" in src)

    def clean(key: str) -> str:
        return " ".join(key.replace("\x00", "").split())

    def add_refs(keys: str, offset: int) -> None:
        # Only \\cref takes a list, and some papers use commas inside label names
        for key in [keys] if clean(keys) in refs.labels else keys.split(","):
            if (key := clean(key)) and "#" not in key and "\\" not in key:
                refs.references.append((key, offset))

    for m in _LABEL_RE.finditer(src):
        refs.labels.setdefault(clean(m.group(1)), m.start())
    for m in _OPTION_LABEL_RE.finditer(src):
        refs.labels.setdefault(clean(m.group(1)), m.start())
    for key, offset in option_labels:
        refs.labels.setdefault(clean(key), offset)
    if templates:
        use = re.compile(r"\\(" + "|".join(map(re.escape, templates)) + r")(?![A-Za-z])\*?((?:\s*\{[^{}]*\})+)")
        for m in use.finditer(src):
            args = _GROUP_RE.findall(m.group(2))
            for is_label, prefix, number, suffix in templates[m.group(1)]:
                if number > len(args):
                    continue
                for arg in args[number - 1].split(","):
                    key = clean(prefix + arg.strip() + suffix)
                    if is_label:
                        refs.labels.setdefault(key, m.start())
                    else:
                        add_refs(key, m.start())

    for m in _REF_RE.finditer(src, body.end()):
        if m.group(1) in templates:
            continue
        if m.group(1) == "hyperref":
            if m.group(2):
                add_refs(m.group(2), m.start())
            continue
        groups = _GROUP_RE.findall(m.group(3))
        for group in groups[: 2 if m.group(1).endswith("range") else 1]:
            add_refs(group, m.start())
    for m in _FLOAT_RE.finditer(src, body.end()):
        end = src.find(f"\\end{{{m.group(1)}}}", m.end())
        if end == -1:
            continue
        labels = [key for key, offset in refs.labels.items() if m.start() < offset < end]
        if labels:
            refs.floats.append(FloatEnv(env=m.group(1).rstrip("*"), offset=m.start(), labels=labels))

    for m in _CITE_RE.finditer(src, body.end()):
        for key in m.group(2).split(","):
            if (key := clean(key)) and not re.search(r"[#\\*]", key):
                refs.citations.append((key, m.start()))
    if read_bibliography:
        refs.bibliography, refs.missing_bibliographies = _bib_keys(raw, Path(path))
    return refs
