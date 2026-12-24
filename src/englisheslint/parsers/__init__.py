"""Document parsers for LaTeX, Markdown, plain text, and source code."""

from __future__ import annotations

from pathlib import Path

from englisheslint.models import Document
from englisheslint.parsers.code import extract_code_inventory
from englisheslint.parsers.latex import parse_latex
from englisheslint.parsers.text import parse_text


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


def parse_document(text: str, path: str = "<string>", doc_format: str | None = None) -> Document:
    fmt = doc_format or detect_format(path, text)
    if fmt == "latex":
        return parse_latex(text, path=path)
    return parse_text(text, path=path, doc_format=fmt)


__all__ = [
    "detect_format",
    "extract_code_inventory",
    "parse_document",
    "parse_latex",
    "parse_text",
]
