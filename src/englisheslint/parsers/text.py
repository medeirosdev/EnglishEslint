"""Markdown and plain-text parser preserving exact source positions."""

from __future__ import annotations

import re

from englisheslint.models import Document, ListBlock, ListItem, Section
from englisheslint.parsers.common import (
    _CITE_TOKEN,
    _MATH_TOKEN,
    MappedText,
    build_paragraph,
    classify_section_kind,
)
from englisheslint.source import LineIndex

_HEADING_RE = re.compile(r"^ {0,3}(#{1,6})\s+(.+?)\s*#*\s*$")
_SETEXT_RE = re.compile(r"^ {0,3}(=+|-+)\s*$")
_FENCE_RE = re.compile(r"^\s*(?:[-*+]\s+)?(`{3,}|~{3,})(.*)$")
_LIST_ITEM_RE = re.compile(r"^\s*(?:[-*+]|\d{1,9}[.)])\s+(?=\S)")
_BOLD_LEAD_RE = re.compile(r"(?:\*\*[^*]+\*\*|__[^_]+__)")
_RULE_RE = re.compile(r"^\s*(?:(?:-\s*){3,}|(?:\*\s*){3,}|(?:_\s*){3,})$")
_LINK_DEF_RE = re.compile(r"^ {0,3}\[[^\]^][^\]]*\]:\s*\S+")
_FOOTNOTE_DEF_RE = re.compile(r"^ {0,3}\[\^[^\]]+\]:\s*")
_FRONT_MATTER_RE = re.compile(r"\A---[ \t]*\n(?:.*\n)*?(?:---|\.\.\.)[ \t]*(?:\n|\Z)")
# Inline code and fences are matched first so that comments shown as examples stay untouched.
_HTML_COMMENT_RE = re.compile(
    r"^ {0,3}(`{3,}|~{3,})[^\n]*\n[\s\S]*?(?:^ {0,3}\1[`~]*[ \t]*$|\Z)|(?P<tick>`+)(?!`)[^\n]*?(?<!`)(?P=tick)(?!`)"
    r"|(?P<comment><!--[\s\S]*?-->)",
    re.MULTILINE,
)

_CODE_RE = re.compile(r"(?<!`)(`+)(?!`)(.+?)(?<!`)\1(?!`)", re.DOTALL)
_INLINE_MATH_RE = re.compile(r"\$\$[^$]+\$\$|(?<![\\$\w])\$(?=\S)[^$\n]*(?<=[^\s\\])\$(?!\d)|\\\(.+?\\\)|\\\[.+?\\\]")
_PANDOC_CITE_RE = re.compile(r"\[[^\[\]]*(?<![\w.])-?@[\w][^\[\]]*\]")
_PANDOC_TEXT_CITE_RE = re.compile(r"(?<![\w.`/])-?@(?=[\w:.-]*\d{2})[A-Za-z_][\w:.-]*\w(?:\s*\[[^\]]*\])?")
_NUMERIC_CITE_RE = re.compile(r"\[\d+(?:\s*[-,–]\s*\d+)*\](?!\()")
_FOOTNOTE_REF_RE = re.compile(r"\[\^[^\]]+\]")
_INLINE_SUBS: tuple[tuple[re.Pattern, str | int], ...] = (
    (re.compile(r"!?\[((?:[^\[\]]|\[[^\]]*\])*)\]\((?:[^()]|\([^)]*\))*\)"), 1),
    (re.compile(r"!?\[([^\[\]]+)\]\[[^\]]*\]"), 1),
    (re.compile(r"<(?:https?://|mailto:)[^>\s]+>|(?<![\w/])https?://[^\s)>\]]*[^\s)>\].,;:!?]"), "URL"),
    (re.compile(r"</?[A-Za-z][^<>]*>"), " "),
    (re.compile(r"\*\*(?=\S)(.+?)(?<=\S)\*\*", re.DOTALL), 1),
    (re.compile(r"(?<!\w)__(?=\S)(.+?)(?<=\S)__(?!\w)", re.DOTALL), 1),
    (re.compile(r"(?<![\w*\\])\*(?=\S)([^*]+?)(?<=\S)\*(?!\*)"), 1),
    (re.compile(r"(?<![\w\\])_(?=\S)([^_]+?)(?<=\S)_(?!\w)"), 1),
    (re.compile(r"\\([!-/:-@\[-`{-~])"), 1),
)
# Markdown characters inside inline code are hidden from the substitutions above.
_HIDE = str.maketrans({ch: chr(0xE000 + n) for n, ch in enumerate("*_[]()<>\\$@`!:/")})
_REVEAL = {v: chr(k) for k, v in _HIDE.items()}
_REVEAL_TABLE = str.maketrans(_REVEAL)


class _TextParser:
    def __init__(self, text: str, path: str, doc_format: str) -> None:
        self.markdown = doc_format == "markdown"
        self.raw = text
        self.src = self._mask(text) if self.markdown else text
        self.lines = LineIndex(text)
        self.doc = Document(path=path, doc_format=doc_format, raw_text=text, lines=text.split("\n"))
        self.last_line = max(1, len(self.doc.lines) - (1 if text.endswith("\n") else 0))
        self.sections: list[Section] = []
        self.section = Section(title="Document", kind="body", level=0, line=1, end_line=self.last_line)
        self.para: list[tuple[int, int]] = []  # source ranges of the lines in the open paragraph
        self.kind = "prose"
        self.list: ListBlock | None = None

    @staticmethod
    def _mask(text: str) -> str:
        """Blank front matter and HTML comments with NULs, keeping line breaks and offsets."""

        def blank(m: re.Match) -> str:
            return re.sub(r"[^\n]", "\x00", m.group(0))

        if (m := _FRONT_MATTER_RE.match(text)) and ":" in m.group(0):
            text = blank(m) + text[m.end() :]
        return _HTML_COMMENT_RE.sub(lambda m: blank(m) if m.group("comment") else m.group(0), text)

    def clean(self, mapped: MappedText) -> MappedText:
        mapped = mapped.sub(re.compile("\x00+"), "")
        if not self.markdown:
            return mapped
        title = self.section.title

        # Inline code: record the token and hide its characters from later substitutions.
        parts: list[str] = []
        offs: list[int] = []
        last = 0
        for m in _CODE_RE.finditer(mapped.text):
            parts.append(mapped.text[last : m.start()])
            offs.extend(mapped.offs[last : m.start()])
            body = m.group(2)
            a, b = m.span(2)
            parts.append(body.translate(_HIDE))
            offs.extend(mapped.offs[a:b])
            self.doc.code_spans.append((mapped.offs[a], mapped.offs[b - 1] + 1))
            self.doc.code_tokens.append((self.lines.line_at(mapped.offs[a]), body.strip(), title))
            last = m.end()
        parts.append(mapped.text[last:])
        offs.extend(mapped.offs[last:])
        mapped = MappedText("".join(parts), offs)

        mapped = mapped.sub(_INLINE_MATH_RE, _MATH_TOKEN)
        for regex in (_PANDOC_CITE_RE, _PANDOC_TEXT_CITE_RE, _NUMERIC_CITE_RE):
            for m in regex.finditer(mapped.text):
                self.doc.citations.append((self.lines.line_at(mapped.offs[m.start()]), m.group(0), title))
            mapped = mapped.sub(regex, _CITE_TOKEN)
        mapped = mapped.sub(_FOOTNOTE_REF_RE, "")
        for regex, repl in _INLINE_SUBS:
            mapped = mapped.sub(regex, repl)
        return MappedText(mapped.text.translate(_REVEAL_TABLE), mapped.offs)

    def flush(self) -> None:
        if not self.para:
            return
        parts: list[str] = []
        offs: list[int] = []
        for start, end in self.para:
            parts.append(self.src[start:end] + "\n")
            offs.extend(range(start, end + 1))
        self.para = []
        kind, self.kind = self.kind, "prose"
        para = build_paragraph(
            self.clean(MappedText("".join(parts), offs)), self.raw, self.lines, self.section.title, kind
        )
        if para is not None:
            self.section.paragraphs.append(para)
            if kind == "list" and self.list is not None:
                item = self.list.items[-1]
                item.clean_text = f"{item.clean_text} {para.text}".strip()

    def close_list(self, end_line: int) -> None:
        self.flush()
        if self.list is not None:
            self.list.end_line = max(self.list.line, end_line)
            self.section.list_blocks.append(self.list)
            self.list = None

    def heading(self, start: int, end: int, level: int, line_no: int) -> None:
        self.close_list(line_no - 1)
        cur = self.section
        if cur.paragraphs or cur.list_blocks:
            cur.end_line = max(cur.line, line_no - 1)
            self.sections.append(cur)
        tokens = list(self.doc.code_tokens), list(self.doc.citations)
        title = self.clean(MappedText.from_source(self.src, start, end)).text
        self.doc.code_tokens, self.doc.citations = tokens
        title = " ".join(title.replace(_CITE_TOKEN, "").split())
        self.section = Section(
            title=title, kind=classify_section_kind(title), level=level, line=line_no, end_line=self.last_line
        )

    def run(self) -> Document:
        fence = ""
        in_math = False
        after_blank = True
        pos = 0
        for idx, raw_line in enumerate(self.src.split("\n"), start=1):
            start, end = pos, pos + len(raw_line)
            pos = end + 1
            visible = raw_line.replace("\x00", "")
            stripped = visible.strip()

            if self.markdown:
                fm = _FENCE_RE.match(raw_line)
                if fence:
                    if fm and fm.group(1).startswith(fence) and not fm.group(2).strip():
                        fence = ""
                    continue
                if fm and "`" not in fm.group(2):
                    self.flush()
                    fence = fm.group(1)
                    continue
                if in_math or stripped.startswith("$$"):
                    self.flush()
                    if stripped.count("$$") % 2:
                        in_math = not in_math
                    continue

            if not stripped:
                if raw_line and "\x00" in raw_line:
                    continue  # a comment line does not end the paragraph
                self.flush()
                after_blank = True
                continue
            was_blank, after_blank = after_blank, False

            if not self.markdown:
                self.para.append((start, end))
                continue

            setext = _SETEXT_RE.match(visible)
            if setext and self.para and self.kind == "prose" and self.list is None:
                h_start, h_end = self.para[0][0], self.para[-1][1]
                first_line = idx - len(self.para)
                self.para = []
                self.heading(h_start, h_end, 1 if setext.group(1)[0] == "=" else 2, first_line)
                continue
            if _RULE_RE.match(stripped):
                self.close_list(idx - 1)
                continue
            if stripped.startswith("|") or (_LINK_DEF_RE.match(visible) and not self.para):
                self.flush()
                continue
            if hm := _HEADING_RE.match(visible):
                lead = raw_line.index("#")
                self.heading(start + raw_line.index(hm.group(2)[0], lead + len(hm.group(1))),
                             start + len(raw_line.rstrip().rstrip("#")), len(hm.group(1)), idx)  # fmt: skip
                continue

            indented = visible.startswith(("  ", "\t"))
            if lm := _LIST_ITEM_RE.match(raw_line):
                # Deep indentation after a blank line, outside a list, is a code block.
                if not (self.list is None and was_blank and visible.startswith(("    ", "\t"))):
                    self.flush()
                    if self.list is None:
                        self.list = ListBlock(
                            env_name="markdown-list", line=idx, end_line=idx, section=self.section.title
                        )
                    body = raw_line[lm.end() :]
                    self.list.items.append(
                        ListItem(
                            line=idx, raw_text=raw_line, clean_text="", has_bold_lead=bool(_BOLD_LEAD_RE.match(body))
                        )
                    )
                    self.kind = "list"
                    self.para.append((start + lm.end(), end))
                    continue
            if self.list is not None:
                if not was_blank or indented:  # continuation of the current item
                    self.kind = "list"
                    self.para.append((start, end))
                    continue
                self.close_list(idx - 1)
            if was_blank and visible.startswith(("    ", "\t")):
                after_blank = True  # indented code block
                continue
            if fm := _FOOTNOTE_DEF_RE.match(raw_line):
                self.flush()
                self.kind = "footnote"
                start += fm.end()
            quote = re.compile(r"\s*(?:>\s?)+").match(self.src, start, end)
            self.para.append((quote.end() if quote else start, end))

        self.close_list(self.last_line)
        if self.section.paragraphs or self.section.list_blocks or not self.sections:
            self.sections.append(self.section)
        self.doc.sections = self.sections
        return self.doc


def parse_text(text: str, path: str = "<string>", doc_format: str = "markdown") -> Document:
    return _TextParser(text, path, doc_format).run()
