"""LaTeX-aware parser that extracts readable prose while preserving exact line numbers."""

from __future__ import annotations

import re

from englisheslint.models import Document, ListBlock, ListItem, Paragraph, Section
from englisheslint.parsers.common import (
    _CITE_TOKEN,
    _MATH_TOKEN,
    classify_section_kind,
    split_paragraph_into_sentences,
)

# Environments whose bodies are non-prose (math, code, figures, tables, bib)
_SKIP_ENVS = frozenset(
    {
        "equation",
        "equation*",
        "align",
        "align*",
        "gather",
        "gather*",
        "multline",
        "multline*",
        "eqnarray",
        "eqnarray*",
        "flalign",
        "flalign*",
        "displaymath",
        "math",
        "split",
        "verbatim",
        "lstlisting",
        "minted",
        "algorithm",
        "algorithm*",
        "algorithmic",
        "algorithm2e",
        "tikzpicture",
        "tikzcd",
        "pgfpicture",
        "tabular",
        "tabular*",
        "tabularx",
        "longtable",
        "table",
        "table*",
        "figure",
        "figure*",
        "thebibliography",
        "filecontents",
        "filecontents*",
        "comment",
        "keywords",
        "IEEEkeywords",
    }
)

_LIST_ENVS = frozenset({"itemize", "enumerate", "description"})

_UNWRAP_CMDS = frozenset(
    {
        "textbf",
        "textit",
        "emph",
        "underline",
        "textsc",
        "textsf",
        "textrm",
        "text",
        "mbox",
        "textnormal",
        "textup",
        "textsl",
        "footnote",
        "enquote",
        "quote",
        "texttt",
        "code",
    }
)

_DROP_ARG_CMDS = frozenset(
    {
        "label",
        "ref",
        "eqref",
        "autoref",
        "cref",
        "Cref",
        "pageref",
        "cite",
        "citep",
        "citet",
        "parencite",
        "textcite",
        "autocite",
        "footcite",
        "citeauthor",
        "citeyear",
        "nocite",
        "includegraphics",
        "bibliographystyle",
        "bibliography",
        "addbibresource",
        "vspace",
        "hspace",
        "vspace*",
        "hspace*",
        "input",
        "include",
        "usepackage",
        "documentclass",
        "hypersetup",
        "SetKw",
        "todo",
        "GenInput",
        "Pending",
    }
)

_BEGIN_ENV_RE = re.compile(r"\\begin\{([^}]+)\}")
_END_ENV_RE = re.compile(r"\\end\{([^}]+)\}")
_SECTION_RE = re.compile(
    r"\\(chapter|section|subsection|subsubsection|paragraph|Sec)\*?(?:\[[^\]]*\])?\{((?:[^{}]|\{[^{}]*\})*)\}(?:\{((?:[^{}]|\{[^{}]*\})*)\})?"
)
_INLINE_IF_ELSE_RE = re.compile(r"\\if[a-zA-Z]+\b(.*?)\\else\b.*?\\fi\b", re.DOTALL)
_INLINE_IF_NOELSE_RE = re.compile(r"\\if[a-zA-Z]+\b(.*?)\\fi\b", re.DOTALL)
_DATA_KEY_ARG_RE = re.compile(r"^[A-Za-z0-9._@/-]+$")
_CITATION_RE = re.compile(
    r"\\(?:cite|citep|citet|parencite|textcite|autocite|footcite|citeauthor|citeyear)\*?(?:\[[^\]]*\])*\{([^}]+)\}"
)
_CODE_TOKEN_RE = re.compile(
    r"\\(?:texttt|code)\{([^}]+)\}|\\(?:verb|lstinline)(.)(.+?)\2"
)
_BOLD_LEAD_ITEM_RE = re.compile(
    r"^\s*\\item(?:\[[^\]]*\])?\s*(?:\\textbf\{[^}]+\}|\\emph\{[^}]+\}|\\textit\{[^}]+\})\s*[:\-–—]?"
)
_ITEM_PREFIX_RE = re.compile(r"^\s*\\item(?:\[([^\]]*)\])?\s*")
_URL_RE = re.compile(r"\\url\{[^}]+\}")
_HREF_RE = re.compile(r"\\href\{[^}]+\}\{((?:[^{}]|\{[^{}]*\})*)\}")
_REF_CMD_RE = re.compile(r"\\(?:ref|eqref|autoref|cref|Cref|pageref)\{[^}]+\}")
_INLINE_MATH_RE = re.compile(r"(?<!\\)\$[^$]+\$|\\\(.*?\\\)")
_DISPLAY_MATH_SINGLE_RE = re.compile(r"\\\[.*?\\\]|\$\$.*?\$\$")
_LAYOUT_ONLY_RE = re.compile(
    r"^\s*(?:\\(?:maketitle|tableofcontents|listoffigures|listoftables|newpage|clearpage|pagebreak|"
    r"centering|raggedright|raggedleft|noindent|par|bigskip|medskip|smallskip|hfill|vfill|"
    r"appendix|printbibliography|onecolumn|twocolumn|IEEEpeerreviewmaketitle|title|author|date|thanks|"
    r"affil|keywords|IEEEkeywords|label|vspace\*?|hspace\*?|bibliographystyle|bibliography|input|include)\b.*)$"
)


def strip_latex_comment(line: str) -> str:
    """Remove unescaped % comments while preserving \\%."""
    i = 0
    n = len(line)
    while i < n:
        if line[i] == "%":
            # Count preceding backslashes
            bs = 0
            j = i - 1
            while j >= 0 and line[j] == "\\":
                bs += 1
                j -= 1
            if bs % 2 == 0:
                return line[:i]
        i += 1
    return line


def _unwrap_braced_commands(text: str) -> str:
    """Iteratively unwrap formatting commands like \\textbf{...} and remove drop-arg commands."""
    # Handle \href{url}{label} -> label
    text = _HREF_RE.sub(r"\1", text)
    text = _URL_RE.sub("URL", text)
    text = _REF_CMD_RE.sub("1", text)

    # Iteratively process \cmd{...} with balanced braces
    out: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        if text[i] == "\\" and i + 1 < n and text[i + 1].isalpha():
            j = i + 1
            while j < n and (text[j].isalpha() or text[j] == "*"):
                j += 1
            cmd = text[i + 1 : j]

            # Skip optional [...] args
            k = j
            while k < n and text[k] == "[":
                depth_b = 1
                k += 1
                while k < n and depth_b > 0:
                    if text[k] == "[":
                        depth_b += 1
                    elif text[k] == "]":
                        depth_b -= 1
                    k += 1

            if cmd in _UNWRAP_CMDS and k < n and text[k] == "{":
                depth = 1
                start = k + 1
                k += 1
                while k < n and depth > 0:
                    if text[k] == "{" and (k == 0 or text[k - 1] != "\\"):
                        depth += 1
                    elif text[k] == "}" and (k == 0 or text[k - 1] != "\\"):
                        depth -= 1
                    k += 1
                inner = text[start : k - 1]
                out.append(_unwrap_braced_commands(inner))
                i = k
                continue

            if cmd in _DROP_ARG_CMDS:
                # Consume any following {...} groups belonging to this command
                while k < n and text[k] == "{":
                    depth = 1
                    k += 1
                    while k < n and depth > 0:
                        if text[k] == "{" and (k == 0 or text[k - 1] != "\\"):
                            depth += 1
                        elif text[k] == "}" and (k == 0 or text[k - 1] != "\\"):
                            depth -= 1
                        k += 1
                i = k
                continue

            if cmd in ("verb", "lstinline") and j < n:
                delim = text[j]
                end_pos = text.find(delim, j + 1)
                if end_pos != -1:
                    out.append(text[j + 1 : end_pos])
                    i = end_pos + 1
                    continue

            # Unknown standalone macro (like \LaTeX, \noindent, \par, etc.)
            if cmd in ("LaTeX", "TeX", "BibTeX"):
                out.append(cmd)
                i = j
                continue
            if cmd in ("noindent", "par", "centering", "newline", "linebreak", "quad", "qquad", "xspace"):
                out.append(" ")
                i = j
                continue
            # Handle numeric/data macros like \N{bench/repos} or \NP{rep/n}{?} -> single number placeholder
            if k < n and text[k] == "{":
                depth = 1
                start = k + 1
                k += 1
                while k < n and depth > 0:
                    if text[k] == "{" and (k == 0 or text[k - 1] != "\\"):
                        depth += 1
                    elif text[k] == "}" and (k == 0 or text[k - 1] != "\\"):
                        depth -= 1
                    k += 1
                inner = text[start : k - 1]
                # If inner looks like a key path (contains '/' or '_' and no spaces), treat as a data macro -> "10"
                if ("/" in inner or "_" in inner) and " " not in inner and _DATA_KEY_ARG_RE.match(inner):
                    # Also consume an optional second fallback argument like \NP{key}{?}
                    if k < n and text[k] == "{":
                        depth2 = 1
                        k += 1
                        while k < n and depth2 > 0:
                            if text[k] == "{" and (k == 0 or text[k - 1] != "\\"):
                                depth2 += 1
                            elif text[k] == "}" and (k == 0 or text[k - 1] != "\\"):
                                depth2 -= 1
                            k += 1
                    out.append("10")
                    i = k
                    continue
                out.append(_unwrap_braced_commands(inner))
                i = k
                continue

            # Short all-caps value macros like \RA -> "10"
            if cmd.isupper() and 2 <= len(cmd) <= 4:
                out.append("10")
                i = j
                continue

            i = j
            continue

        out.append(text[i])
        i += 1

    return "".join(out)


def _resolve_inline_conditionals(line: str) -> str:
    """Resolve single-line \\if... A \\else B \\fi conditionals by keeping the primary branch."""
    prev = None
    cur = line
    while cur != prev:
        prev = cur
        cur = _INLINE_IF_ELSE_RE.sub(r"\1", cur)
        cur = _INLINE_IF_NOELSE_RE.sub(r"\1", cur)
    return cur


def clean_latex_line(line: str) -> str:
    """Convert a single LaTeX prose line into clean readable text."""
    text = _resolve_inline_conditionals(line)
    text = re.sub(r"\\(?:if[a-zA-Z]+|else|fi)\b", " ", text)
    text = _CITATION_RE.sub(f" {_CITE_TOKEN} ", text)
    text = _DISPLAY_MATH_SINGLE_RE.sub(f" {_MATH_TOKEN} ", text)
    text = _INLINE_MATH_RE.sub(f" {_MATH_TOKEN} ", text)
    text = _unwrap_braced_commands(text)
    # Replace LaTeX quotes and special escapes
    text = text.replace("``", '"').replace("''", '"')
    text = text.replace("~", " ").replace(r"\,", " ").replace(r"\ ", " ")
    text = text.replace(r"\%", "%").replace(r"\&", "&").replace(r"\_", "_").replace(r"\#", "#").replace(r"\$", "$")
    text = text.replace(r"\\", " ")
    # Remove stray braces left over from grouping
    text = text.replace("{", "").replace("}", "")
    text = re.sub(r"\s+", " ", text).strip()
    return text


def parse_latex(text: str, path: str = "<string>") -> Document:
    """Parse a LaTeX file into a structured Document with accurate line numbers."""
    raw_lines = text.splitlines()
    doc = Document(path=path, doc_format="latex", raw_text=text, lines=raw_lines)

    has_begin_doc = any(r"\begin{document}" in strip_latex_comment(ln) for ln in raw_lines)
    in_document = not has_begin_doc

    sections: list[Section] = []
    current_section = Section(
        title="Document",
        kind="body",
        level=0,
        line=1,
        end_line=len(raw_lines) or 1,
    )

    skip_env_stack: list[str] = []
    in_display_math = False
    # Multi-line \if... \else \fi tracking: stack of booleans (True = active branch, False = skipping \else)
    if_stack: list[bool] = []
    list_stack: list[ListBlock] = []
    current_item_clean: list[tuple[int, str]] = []
    current_item_raw: list[tuple[int, str]] = []
    current_item_obj: ListItem | None = None

    para_clean: list[tuple[int, str]] = []
    para_raw: list[tuple[int, str]] = []

    def flush_paragraph(is_list_item: bool = False) -> None:
        nonlocal para_clean, para_raw
        if para_clean:
            p = split_paragraph_into_sentences(
                para_clean, para_raw, current_section.title, is_list_item=is_list_item
            )
            if p is not None:
                current_section.paragraphs.append(p)
        para_clean = []
        para_raw = []

    def flush_list_item() -> None:
        nonlocal current_item_clean, current_item_raw, current_item_obj
        if current_item_obj is not None and current_item_clean:
            current_item_obj.clean_text = " ".join(t for _, t in current_item_clean).strip()
            current_item_obj.raw_text = "\n".join(t for _, t in current_item_raw)
            p = split_paragraph_into_sentences(
                current_item_clean, current_item_raw, current_section.title, is_list_item=True
            )
            if p is not None:
                current_section.paragraphs.append(p)
        current_item_clean = []
        current_item_raw = []
        current_item_obj = None

    def start_new_section(title: str, kind: str, level: int, line_no: int) -> None:
        nonlocal current_section
        flush_list_item()
        flush_paragraph()
        if current_section.paragraphs or current_section.list_blocks or current_section.kind == "abstract":
            current_section.end_line = max(current_section.line, line_no - 1)
            sections.append(current_section)
        current_section = Section(
            title=title,
            kind=kind,
            level=level,
            line=line_no,
            end_line=len(raw_lines) or line_no,
        )

    for idx, raw_line in enumerate(raw_lines, start=1):
        no_comment = strip_latex_comment(raw_line)
        stripped = no_comment.strip()

        if not in_document:
            if r"\begin{document}" in stripped:
                in_document = True
            continue

        if r"\end{document}" in stripped:
            flush_list_item()
            flush_paragraph()
            break

        # Handle multi-line \if... / \else / \fi blocks (keep primary branch, skip \else branch)
        resolved_line = _resolve_inline_conditionals(no_comment)
        r_stripped = resolved_line.strip()
        if re.match(r"^\\if[a-zA-Z]+\b", r_stripped) and r"\fi" not in r_stripped:
            parent_active = all(if_stack) if if_stack else True
            if_stack.append(parent_active)
            rest_after_if = re.sub(r"^\\if[a-zA-Z]+\b\s*", "", r_stripped)
            if not rest_after_if:
                continue
            no_comment = rest_after_if
            stripped = rest_after_if
        elif re.match(r"^\\else\b", r_stripped) and if_stack:
            flush_paragraph()
            if_stack[-1] = False
            continue
        elif re.match(r"^\\fi\b", r_stripped) and if_stack:
            if_stack.pop()
            rest_after_fi = re.sub(r"^\\fi\b\s*", "", r_stripped)
            if not rest_after_fi:
                continue
            no_comment = rest_after_fi
            stripped = rest_after_fi
        else:
            # Handle mid-line \else (e.g. "\emph{Conclusion.} \else")
            if r"\else" in r_stripped and r"\if" not in r_stripped and if_stack:
                before_else = r_stripped.split(r"\else", 1)[0].strip()
                if all(if_stack) and before_else:
                    cleaned_b = clean_latex_line(before_else)
                    if cleaned_b:
                        para_clean.append((idx, cleaned_b))
                        para_raw.append((idx, before_else))
                flush_paragraph()
                if_stack[-1] = False
                continue
            no_comment = resolved_line
            stripped = r_stripped

        if if_stack and not all(if_stack):
            # Still track nested \if...\fi while skipping \else branch
            if re.search(r"\\if[a-zA-Z]+\b", stripped) and r"\fi" not in stripped:
                if_stack.append(False)
            elif r"\fi" in stripped:
                if_stack.pop()
            continue

        # Handle multi-line display math \[ ... \] or $$ ... $$
        if in_display_math:
            if r"\]" in stripped or "$$" in stripped:
                in_display_math = False
            continue
        if (stripped.startswith(r"\[") and r"\]" not in stripped) or (
            stripped.startswith("$$") and stripped.count("$$") == 1
        ):
            flush_paragraph()
            in_display_math = True
            continue

        # Handle skipped environments (math, tables, code, figures)
        if skip_env_stack:
            for m in _BEGIN_ENV_RE.finditer(stripped):
                env = m.group(1).strip()
                if env in _SKIP_ENVS:
                    skip_env_stack.append(env)
            for m in _END_ENV_RE.finditer(stripped):
                env = m.group(1).strip()
                if skip_env_stack and skip_env_stack[-1] == env:
                    skip_env_stack.pop()
            continue

        # Check begin environments
        begin_match = _BEGIN_ENV_RE.search(stripped)
        if begin_match:
            env = begin_match.group(1).strip()
            if env in _SKIP_ENVS:
                flush_paragraph()
                # Check if closed on the same line
                if f"\\end{{{env}}}" not in stripped:
                    skip_env_stack.append(env)
                continue
            if env == "abstract":
                start_new_section("Abstract", "abstract", 1, idx)
                rest = stripped[begin_match.end() :].strip()
                if rest and not rest.startswith(r"\end{abstract}"):
                    cleaned = clean_latex_line(rest)
                    if cleaned:
                        para_clean.append((idx, cleaned))
                        para_raw.append((idx, rest))
                continue
            if env in _LIST_ENVS:
                flush_paragraph()
                lb = ListBlock(env_name=env, line=idx, end_line=idx, section=current_section.title)
                list_stack.append(lb)
                continue

        # Check end environments
        end_match = _END_ENV_RE.search(stripped)
        if end_match:
            env = end_match.group(1).strip()
            if env == "abstract":
                flush_paragraph()
                current_section.end_line = idx
                sections.append(current_section)
                current_section = Section(
                    title="Body", kind="body", level=0, line=idx + 1, end_line=len(raw_lines)
                )
                continue
            if env in _LIST_ENVS and list_stack:
                flush_list_item()
                lb = list_stack.pop()
                lb.end_line = idx
                current_section.list_blocks.append(lb)
                continue

        # Check section headings
        sec_match = _SECTION_RE.search(stripped)
        if sec_match and not list_stack:
            cmd = sec_match.group(1)
            raw_title = clean_latex_line(sec_match.group(2))
            level_map = {
                "chapter": 0,
                "section": 1,
                "subsection": 2,
                "Sec": 2,
                "subsubsection": 3,
                "paragraph": 4,
            }
            if cmd != "paragraph":
                start_new_section(raw_title or cmd.title(), classify_section_kind(raw_title), level_map[cmd], idx)
                rest = stripped[sec_match.end() :].strip()
                if not rest:
                    continue
                # Process any prose appearing on the same line after \section{...}
                no_comment = rest
                stripped = rest

        # Extract citations and code tokens from active prose lines
        for cm in _CITATION_RE.finditer(no_comment):
            doc.citations.append((idx, cm.group(1).strip(), current_section.title))
        for tm in _CODE_TOKEN_RE.finditer(no_comment):
            tok = (tm.group(1) or tm.group(3) or "").strip().replace(r"\_", "_")
            if tok:
                doc.code_tokens.append((idx, tok, current_section.title))

        current_section.raw_lines.append((idx, no_comment))

        # Blank line ends paragraph (outside list item)
        if not stripped:
            if not list_stack:
                flush_paragraph()
            continue

        # Skip pure layout/command lines
        if _LAYOUT_ONLY_RE.match(stripped):
            continue

        # Handle list items
        if list_stack:
            if re.match(r"^\s*\\item\b", stripped):
                flush_list_item()
                has_bold = bool(_BOLD_LEAD_ITEM_RE.match(stripped))
                item_body = _ITEM_PREFIX_RE.sub("", stripped, count=1)
                if not has_bold:
                    # Also check \item[Bold Label:] style in description lists
                    opt_m = re.match(r"^\s*\\item\[([^\]]+)\]", stripped)
                    if opt_m and list_stack[-1].env_name == "description":
                        has_bold = True
                current_item_obj = ListItem(line=idx, raw_text=stripped, clean_text="", has_bold_lead=has_bold)
                list_stack[-1].items.append(current_item_obj)
                cleaned = clean_latex_line(item_body)
                if cleaned:
                    current_item_clean.append((idx, cleaned))
                    current_item_raw.append((idx, stripped))
                continue
            elif current_item_obj is not None:
                cleaned = clean_latex_line(stripped)
                if cleaned:
                    current_item_clean.append((idx, cleaned))
                    current_item_raw.append((idx, stripped))
                continue

        # Regular prose line
        cleaned = clean_latex_line(stripped)
        if cleaned:
            para_clean.append((idx, cleaned))
            para_raw.append((idx, no_comment))

    flush_list_item()
    flush_paragraph()
    if current_section.paragraphs or current_section.list_blocks or not sections:
        current_section.end_line = len(raw_lines) or current_section.line
        sections.append(current_section)

    doc.sections = sections
    return doc
