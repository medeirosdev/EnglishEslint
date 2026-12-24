"""Document parsers for LaTeX, Markdown, plain text, and source code."""

from __future__ import annotations

from pathlib import Path

from englisheslint.models import Document
from englisheslint.parsers.code import extract_code_inventory
from englisheslint.parsers.latex import parse_latex
from englisheslint.parsers.references import collect_references
from englisheslint.parsers.text import parse_text
from englisheslint.source import SourceFile, expand_inputs


def detect_format(path: str | Path, text: str = "") -> str:
    ext = Path(path).suffix.lower()
    if ext in (".tex", ".ltx", ".latex", ".cls", ".sty"):
        return "latex"
    if ext in (".md", ".markdown", ".mdx", ".rst"):
        return "markdown"
    if ext == ".txt":
        # Auto-detect LaTeX pasted in a .txt file
        if r"\begin{document}" in text or r"\section{" in text:
            return "latex"
        return "text"
    if r"\begin{document}" in text or r"\section{" in text or r"\begin{abstract}" in text:
        return "latex"
    return "markdown"


def parse_file(source: SourceFile, doc_format: str | None = None, follow_inputs: bool = True) -> Document:
    """Parse a file from disk, reading LaTeX \\input files in place."""
    fmt = doc_format or detect_format(source.path, source.text)
    if fmt != "latex":
        doc = parse_text(source.text, path=source.path, doc_format=fmt)
        doc.files = [source]
        return doc
    expanded = expand_inputs(source, follow=follow_inputs)
    doc = parse_latex(expanded.text, path=source.path)
    doc.files = expanded.files
    doc.line_map = expanded.line_map
    # Parser warnings carry virtual line numbers; point them at the original files.
    prefix = f"{source.path}:"
    for n, warning in enumerate(doc.warnings):
        line, _, rest = warning[len(prefix) :].partition(":")
        file_idx, file_line, _ = expanded.line_map[int(line) - 1]
        doc.warnings[n] = f"{expanded.files[file_idx].path}:{file_line}:{rest}"
    doc.warnings = expanded.warnings + doc.warnings
    doc.references = collect_references(
        expanded.text, source.path, complete=follow_inputs and not expanded.warnings, read_bibliography=True
    )
    if doc.references:
        doc.warnings.extend(
            f"{source.path}: bibliography file not found: {name}" for name in doc.references.missing_bibliographies
        )
    return doc


def parse_document(text: str, path: str = "<string>", doc_format: str | None = None) -> Document:
    fmt = doc_format or detect_format(path, text)
    if fmt == "latex":
        doc = parse_latex(text, path=path)
        complete = r"\input" not in text and r"\include{" not in text
        doc.references = collect_references(text, path, complete=complete, read_bibliography=False)
        return doc
    return parse_text(text, path=path, doc_format=fmt)


__all__ = [
    "detect_format",
    "extract_code_inventory",
    "parse_document",
    "parse_file",
    "parse_latex",
    "parse_text",
]
