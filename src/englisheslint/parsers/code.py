"""Source code symbol extractor for grounding technical papers against real code."""

from __future__ import annotations

import ast
import re
from pathlib import Path

from englisheslint.models import CodeInventory

_SUPPORTED_EXTS = {
    ".py",
    ".js",
    ".jsx",
    ".ts",
    ".tsx",
    ".java",
    ".c",
    ".h",
    ".cpp",
    ".hpp",
    ".cc",
    ".rs",
    ".go",
    ".rb",
    ".jl",
    ".m",
    ".r",
    ".R",
}

_IGNORE_DIRS = {
    ".git",
    "node_modules",
    "__pycache__",
    ".venv",
    "venv",
    "dist",
    "build",
    "target",
    ".pytest_cache",
}

_GENERIC_DEF_RES = [
    # JS / TS / Java / C# / Rust / Go / C++ functions & classes
    re.compile(r"\b(?:class|struct|enum|interface|trait|type)\s+([A-Za-z_][A-Za-z0-9_]{2,})"),
    re.compile(r"\b(?:function|def|fn|func|sub)\s+([A-Za-z_][A-Za-z0-9_]{2,})"),
    re.compile(r"\b(?:const|let|var)\s+([A-Za-z_][A-Za-z0-9_]{2,})\s*=\s*(?:async\s*)?(?:\([^)]*\)|[A-Za-z_]\w*)\s*=>"),
    # C / C++ / Java method signatures
    re.compile(
        r"^[ \t]*(?:public|private|protected|static|virtual|inline|async|\w+(?:<[^>]+>)?[\*&]?)\s+"
        r"([A-Za-z_][A-Za-z0-9_]{2,})\s*\([^;]*\)\s*(?:const\s*)?\{",
        re.MULTILINE,
    ),
]


def _extract_python_symbols(source: str) -> set[str]:
    symbols: set[str] = set()
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return _extract_generic_symbols(source)

    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            if not (node.name.startswith("__") and node.name.endswith("__")):
                symbols.add(node.name)
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and len(target.id) >= 3:
                    # Capture module constants or snake_case config vars
                    if target.id.isupper() or "_" in target.id:
                        symbols.add(target.id)
    return symbols


def _extract_generic_symbols(source: str) -> set[str]:
    symbols: set[str] = set()
    keywords = {
        "if",
        "for",
        "while",
        "switch",
        "catch",
        "return",
        "else",
        "main",
        "init",
        "test",
        "new",
        "sizeof",
        "typeof",
    }
    for pattern in _GENERIC_DEF_RES:
        for m in pattern.finditer(source):
            name = m.group(1)
            if name not in keywords:
                symbols.add(name)
    return symbols


def extract_code_inventory(paths: list[Path]) -> CodeInventory:
    """Walk one or more code files/directories and extract defined symbols."""
    inventory = CodeInventory()
    collected_files: list[Path] = []

    for p in paths:
        if p.is_file():
            collected_files.append(p)
        elif p.is_dir():
            for child in sorted(p.rglob("*")):
                if any(part in _IGNORE_DIRS for part in child.relative_to(p).parts):
                    continue
                if child.is_file() and child.suffix in _SUPPORTED_EXTS:
                    collected_files.append(child)

    for file_path in collected_files:
        try:
            source = file_path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        if file_path.suffix == ".py":
            syms = _extract_python_symbols(source)
        else:
            syms = _extract_generic_symbols(source)
        # Also include file stem as a valid code reference (e.g., optimizer.py)
        syms.add(file_path.name)
        syms.add(file_path.stem)

        rel = str(file_path)
        inventory.files.append(rel)
        inventory.by_file[rel] = syms
        inventory.symbols.update(syms)

    return inventory
