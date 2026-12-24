"""Markdown and plain-text parser preserving exact line numbers."""

from __future__ import annotations

import re

from englisheslint.models import Document, ListBlock, ListItem, Section
from englisheslint.parsers.common import (
    _MATH_TOKEN,
    classify_section_kind,
    split_paragraph_into_sentences,
)

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*#*$")
_FENCE_RE = re.compile(r"^\s*(?:```|~~~)")
_LIST_ITEM_RE = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+(.*)$")
_MD_BOLD_LEAD_RE = re.compile(r"^\s*(?:\*\*[^*]+\*\*|__[^_]+__)\s*[:\-–—]?")
_INLINE_CODE_RE = re.compile(r"`([^`]+)`")
_MD_LINK_RE = re.compile(r"!?\[([^\]]*)\]\([^)]+\)")
_INLINE_MATH_RE = re.compile(r"\$[^$]+\$")
_NUMERIC_CITE_RE = re.compile(r"\[\d+(?:\s*[-,–]\s*\d+)*\]")


def clean_markdown_line(line: str) -> str:
    text = _INLINE_MATH_RE.sub(f" {_MATH_TOKEN} ", line)
    text = _MD_LINK_RE.sub(r"\1", text)
    text = _INLINE_CODE_RE.sub(r"\1", text)
    # Strip bold/italic markers
    text = re.sub(r"\*\*([^*]+)\*\*", r"\1", text)
    text = re.sub(r"__([^_]+)__", r"\1", text)
    text = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"\1", text)
    text = re.sub(r"(?<!_)_([^_]+)_(?!_)", r"\1", text)
    text = re.sub(r"^>\s*", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def parse_text(text: str, path: str = "<string>", doc_format: str = "markdown") -> Document:
    raw_lines = text.splitlines()
    doc = Document(path=path, doc_format=doc_format, raw_text=text, lines=raw_lines)

    sections: list[Section] = []
    current_section = Section(
        title="Document",
        kind="body",
        level=0,
        line=1,
        end_line=len(raw_lines) or 1,
    )

    in_fence = False
    para_clean: list[tuple[int, str]] = []
    para_raw: list[tuple[int, str]] = []
    active_list: ListBlock | None = None

    def flush_paragraph() -> None:
        nonlocal para_clean, para_raw
        if para_clean:
            p = split_paragraph_into_sentences(para_clean, para_raw, current_section.title)
            if p is not None:
                current_section.paragraphs.append(p)
        para_clean = []
        para_raw = []

    def close_list(end_line: int) -> None:
        nonlocal active_list
        if active_list is not None:
            active_list.end_line = end_line
            current_section.list_blocks.append(active_list)
            active_list = None

    for idx, raw_line in enumerate(raw_lines, start=1):
        stripped = raw_line.strip()

        if _FENCE_RE.match(raw_line):
            flush_paragraph()
            close_list(idx - 1)
            in_fence = not in_fence
            continue

        if in_fence:
            continue

        # Horizontal rules or markdown table separator/rows
        if re.match(r"^\s*(?:[-*_]\s*){3,}$", stripped) or stripped.startswith("|"):
            flush_paragraph()
            close_list(idx - 1)
            continue

        # Headings
        hm = _HEADING_RE.match(stripped) if doc_format == "markdown" else None
        if hm:
            flush_paragraph()
            close_list(idx - 1)
            if current_section.paragraphs or current_section.list_blocks:
                current_section.end_line = max(current_section.line, idx - 1)
                sections.append(current_section)
            title = clean_markdown_line(hm.group(2))
            current_section = Section(
                title=title,
                kind=classify_section_kind(title),
                level=len(hm.group(1)),
                line=idx,
                end_line=len(raw_lines) or idx,
            )
            continue

        # Extract inline code tokens & citations
        for m in _INLINE_CODE_RE.finditer(raw_line):
            tok = m.group(1).strip()
            if tok:
                doc.code_tokens.append((idx, tok, current_section.title))
        for m in _NUMERIC_CITE_RE.finditer(raw_line):
            doc.citations.append((idx, m.group(0), current_section.title))

        current_section.raw_lines.append((idx, raw_line))

        if not stripped:
            flush_paragraph()
            close_list(idx - 1)
            continue

        # Bullet / numbered list items
        lm = _LIST_ITEM_RE.match(raw_line) if doc_format == "markdown" else None
        if lm:
            flush_paragraph()
            item_body = lm.group(1)
            if active_list is None:
                active_list = ListBlock(
                    env_name="markdown-list", line=idx, end_line=idx, section=current_section.title
                )
            has_bold = bool(_MD_BOLD_LEAD_RE.match(item_body))
            cleaned = clean_markdown_line(item_body)
            active_list.items.append(
                ListItem(line=idx, raw_text=raw_line, clean_text=cleaned, has_bold_lead=has_bold)
            )
            if cleaned:
                p = split_paragraph_into_sentences(
                    [(idx, cleaned)], [(idx, raw_line)], current_section.title, is_list_item=True
                )
                if p is not None:
                    current_section.paragraphs.append(p)
            continue

        close_list(idx - 1)
        cleaned = clean_markdown_line(stripped) if doc_format == "markdown" else stripped
        if cleaned:
            para_clean.append((idx, cleaned))
            para_raw.append((idx, raw_line))

    flush_paragraph()
    close_list(len(raw_lines))
    if current_section.paragraphs or current_section.list_blocks or not sections:
        current_section.end_line = len(raw_lines) or current_section.line
        sections.append(current_section)

    doc.sections = sections
    return doc
