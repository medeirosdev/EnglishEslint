"""Reading and writing source files, plus expansion of LaTeX \\input / \\include trees."""

from __future__ import annotations

import re
from bisect import bisect_right
from dataclasses import dataclass, field
from pathlib import Path


class SourceError(Exception):
    """A document could not be read."""


@dataclass
class SourceFile:
    """A decoded text file that can be written back without changing encoding or newlines."""

    path: str
    text: str
    encoding: str = "utf-8"
    newline: str = "\n"
    bom: bool = False
    writable: bool = True


@dataclass
class ExpandedSource:
    """A document whose \\input files were spliced in, with a map back to each origin.

    ``line_map[i]`` describes virtual line ``i + 1`` as ``(file index, line in file, offset in file)``.
    """

    text: str
    files: list[SourceFile]
    line_map: list[tuple[int, int, int]]
    warnings: list[str] = field(default_factory=list)


class LineIndex:
    """Fast character offset -> 1-based line number lookup."""

    def __init__(self, text: str) -> None:
        self.starts = [0]
        self.starts.extend(m.end() for m in re.finditer("\n", text))

    def line_at(self, offset: int) -> int:
        return bisect_right(self.starts, offset)

    def column_at(self, offset: int) -> int:
        return offset - self.starts[self.line_at(offset) - 1] + 1


def read_source(path: str | Path) -> SourceFile:
    """Read a text file, falling back to Windows-1252 / Latin-1 for legacy LaTeX sources."""
    try:
        data = Path(path).read_bytes()
    except OSError as exc:
        raise SourceError(f"Cannot read {path}: {exc.strerror or exc}") from exc

    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        encoding = "utf-16"
        try:
            text = data.decode(encoding)
        except UnicodeDecodeError as exc:
            raise SourceError(f"Cannot decode {path} as UTF-16") from exc
    else:
        for encoding in ("utf-8", "cp1252", "latin-1"):
            try:
                text = data.decode(encoding)
                break
            except UnicodeDecodeError:
                continue
    if "\x00" in text:
        raise SourceError(f"{path} looks like a binary file")

    bom = text.startswith("\ufeff")
    if bom:
        text = text[1:]
    crlf = text.count("\r\n")
    total_cr = text.count("\r")
    newline = "\r\n" if crlf and crlf == text.count("\n") else "\n"
    # Mixed line endings cannot be reproduced after normalization, so --fix leaves such files alone.
    writable = total_cr == 0 or (newline == "\r\n" and total_cr == crlf)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return SourceFile(str(path), text, encoding, newline, bom, writable)


def write_source(source: SourceFile, new_text: str) -> None:
    text = new_text.replace("\n", source.newline) if source.newline != "\n" else new_text
    if source.bom:
        text = "\ufeff" + text
    Path(source.path).write_bytes(text.encode(source.encoding))


# Verbatim material and escapes are matched first so that a % inside them is not taken for a comment.
_PROTECTED = (
    r"\\begin\{(verbatim\*?|Verbatim|lstlisting|minted|comment|filecontents\*?)\}[\s\S]*?\\end\{\1\}"
    r"|\\verb\*?([^A-Za-z\s*])[^\n]*?\2"
    r"|\\(?:url|path|nolinkurl|href)\{[^}\n]*\}"
)
_COMMENT_RE = re.compile(_PROTECTED + r"|\\[\s\S]|(?P<comment>%[^\n]*\n?[ \t]*)")
_INPUT_RE = re.compile(
    _PROTECTED + r"|(?P<comment>%[^\n]*)"
    r"|\\(?P<imp>import|subimport)\*?\{(?P<dir>[^}\n]*)\}\{(?P<impfile>[^}\n]*)\}"
    r"|\\(?:input|include|subfile)(?![A-Za-z])\s*(?:\{(?P<file>[^}\n]*)\}|(?P<bare>[^\s{}\\%]+))"
    r"|\\[\s\S]"
)
_ROOT_RE = re.compile(r"^%\s*!TEX\s+root\s*=\s*(.+?)\s*$", re.IGNORECASE | re.MULTILINE)
_BEGIN_DOC_RE = re.compile(r"^[^%\n]*\\begin\{document\}", re.MULTILINE)
_END_DOC_RE = re.compile(r"^[^%\n]*?(\\end\{document\})", re.MULTILINE)
_TEX_SUFFIXES = {".tex", ".ltx", ".latex"}


def blank_comments(text: str) -> str:
    """Replace LaTeX comments with NUL characters, keeping every offset unchanged.

    Like TeX, this also swallows the newline and the indentation that follow a comment.
    """
    return _COMMENT_RE.sub(
        lambda m: "\x00" * len(m.group(0)) if m.group("comment") is not None else m.group(0), text
    )


def _resolve(name: str, directories: list[Path]) -> tuple[Path | None, bool]:
    """Return (path, is_tex). Non-TeX inputs such as .pgf or .bbl are recognised but not linted."""
    name = name.strip().strip('"')
    suffix = Path(name).suffix.lower()
    if not name or "#" in name or "\\" in name:
        return None, False
    for directory in directories:
        for candidate in (name + ".tex", name):
            path = directory / candidate
            if path.is_file():
                return path, path.suffix.lower() in _TEX_SUFFIXES
    return None, suffix in _TEX_SUFFIXES or suffix == "" or not suffix[1:].isalpha()


def expand_inputs(main: SourceFile, follow: bool = True) -> ExpandedSource:
    """Splice \\input, \\include, \\subfile and \\import files into one text."""
    files = [main]
    parts: list[str] = []
    line_map: list[tuple[int, int, int]] = []
    warnings: list[str] = []
    main_dir = Path(main.path).parent
    root_match = _ROOT_RE.search(main.text)
    root_dir = (main_dir / root_match.group(1)).parent if root_match else main_dir

    def emit(file_idx: int, start: int, end: int) -> None:
        """Append text[start:end] of a file as whole virtual lines."""
        text = files[file_idx].text
        line_no = text.count("\n", 0, start) + 1
        pos = start
        for piece in text[start:end].split("\n"):
            parts.append(piece)
            line_map.append((file_idx, line_no, pos))
            pos += len(piece) + 1
            line_no += 1

    def visit(file_idx: int, start: int, end: int, directory: Path, stack: tuple[Path, ...]) -> None:
        text = files[file_idx].text
        pos = start
        if follow:
            for m in _INPUT_RE.finditer(text, start, end):
                name = m.group("file") or m.group("bare") or m.group("impfile")
                if name is None:
                    continue
                if m.group("imp"):
                    base = directory if m.group("imp") == "subimport" else root_dir
                    sub_dir = base / m.group("dir")
                    search = [sub_dir]
                else:
                    sub_dir = directory
                    search = [directory, root_dir, Path(files[file_idx].path).parent]
                target, is_tex = _resolve(name, search)
                if target is None:
                    if is_tex and pos <= m.start():
                        line = text.count("\n", 0, m.start()) + 1
                        warnings.append(f"{files[file_idx].path}:{line}: input file not found: {name}")
                    continue
                if not is_tex:
                    continue
                resolved = target.resolve()
                if resolved in stack:
                    warnings.append(f"{files[file_idx].path}: circular \\input of {name} ignored")
                    continue
                try:
                    child = read_source(target)
                except SourceError as exc:
                    warnings.append(str(exc))
                    continue
                emit(file_idx, pos, m.start())
                files.append(child)
                c_start, c_end = 0, len(child.text)
                begin = _BEGIN_DOC_RE.search(child.text)
                if begin:  # a subfile carries its own preamble
                    c_start = begin.end()
                    finish = _END_DOC_RE.search(child.text, c_start)
                    c_end = finish.start(1) if finish else c_end
                elif child.text.endswith("\n"):
                    c_end -= 1
                visit(len(files) - 1, c_start, c_end, sub_dir, (*stack, resolved))
                pos = m.end()
        emit(file_idx, pos, end)

    visit(0, 0, len(main.text), root_dir, (Path(main.path).resolve(),))
    return ExpandedSource("\n".join(parts), files, line_map, warnings)
