"""LaTeX parser that extracts readable prose while keeping the source position of every character.

The walker reads the document once, left to right. Formatting commands are dropped and their
arguments read as normal text, so commands and arguments may span any number of lines.
"""

from __future__ import annotations

import re
import unicodedata

from englisheslint.models import Document, ListBlock, ListItem, Section
from englisheslint.parsers.common import (
    _CITE_TOKEN,
    _MATH_TOKEN,
    MappedText,
    build_paragraph,
    classify_section_kind,
)
from englisheslint.source import LineIndex, blank_comments

# Environments whose bodies are not prose. Block-level ones also end the current paragraph.
_SKIP_ENVS = frozenset(
    """
    equation align gather multline eqnarray flalign alignat displaymath math split dmath subequations
    IEEEeqnarray array prooftree cases
    verbatim Verbatim lstlisting minted algorithmic algorithm2e filecontents comment
    tikzpicture tikzcd pgfpicture forest axis picture
    tabular tabularx tabulary tabu longtable longtblr tblr threeparttable deluxetable
    thebibliography keywords IEEEkeywords keyword CCSXML
    """.split()
)
# Floats are skipped too, but they interrupt neither the sentence nor the paragraph around them.
_FLOAT_ENVS = frozenset(
    """
    table figure algorithm listing wrapfigure wraptable sidewaysfigure sidewaystable SCfigure
    teaserfigure marginfigure margintable
    """.split()
)
_LIST_ENVS = frozenset({"itemize", "enumerate", "description", "compactitem", "compactenum", "inparaenum"})
_VERBATIM_ENVS = frozenset({"verbatim", "Verbatim", "lstlisting", "minted", "comment", "filecontents"})

# Commands that vanish together with all their arguments.
_DROP_CMDS = frozenset(
    """
    label nocite citestyle setcitestyle bibliographystyle bibliography addbibresource printbibliography
    includegraphics graphicspath vspace hspace input include subfile import subimport includeonly
    usepackage RequirePackage documentclass hypersetup geometry PassOptionsToPackage
    title subtitle author date affil affiliation institute institution address email orcid keywords
    IEEEkeywords IEEEauthorblockN IEEEauthorblockA icmltitle icmlauthor icmlaffiliation
    icmlcorrespondingauthor icmlkeywords ccsdesc acmConference acmDOI acmISBN acmPrice acmYear
    setcopyright copyrightyear received titlerunning authorrunning markboth markright pagestyle
    thispagestyle pagenumbering setlength addtolength setcounter addtocounter stepcounter
    refstepcounter numberwithin newtheorem theoremstyle newcolumntype definecolor colorlet
    DeclareMathOperator lstset lstdefinestyle tikzset usetikzlibrary captionsetup newlength
    newcounter newenvironment renewenvironment addcontentsline phantomsection todo index glsadd
    phantom hphantom vphantom footnotemark bibitem SetKw GenInput Pending pdfinfo pacs preprint
    linespread hyphenation special write input@path color pagecolor rowcolor cellcolor
    """.split()
)
# Commands whose first N arguments are settings; the next argument is text.
_SKIP_ARGS = {
    "textcolor": 1, "colorbox": 1, "fcolorbox": 2, "foreignlanguage": 1, "resizebox": 2, "scalebox": 1,
    "raisebox": 1, "parbox": 1, "fontsize": 2, "href": 1, "hyperlink": 1, "hypertarget": 1,
    "rotatebox": 1, "selectlanguage": 1, "mintinline": 1, "begingroup": 0,
}  # fmt: skip
_DEFINITION_CMDS = frozenset(
    "newcommand renewcommand providecommand DeclareRobustCommand def gdef edef let newif".split()
)
_CODE_CMDS = frozenset({"texttt", "code", "mintinline", "lstinline"})
_SECTION_LEVELS = {"part": 0, "chapter": 0, "section": 1, "subsection": 2, "Sec": 2, "subsubsection": 3}
_TEXT_MACROS = {
    "LaTeX": "LaTeX", "TeX": "TeX", "BibTeX": "BibTeX", "ldots": "...", "dots": "...",
    "textellipsis": "...", "textemdash": "—", "textendash": "–", "textbackslash": "\\",
    "textasciitilde": "~", "textunderscore": "_", "textquotesingle": "'", "S": "§", "ss": "ß",
    "o": "ø", "O": "Ø", "l": "ł", "L": "Ł", "ae": "æ", "AE": "Æ", "oe": "œ", "OE": "Œ", "aa": "å",
    "AA": "Å", "i": "i", "j": "j", "quad": " ", "qquad": " ", "newline": " ", "linebreak": " ",
    "item": " ", "and": " ",
}  # fmt: skip
# Usual definitions of shorthand macros, used when the document does not define them itself.
_FALLBACK_MACROS = {
    "eg": "e.g.", "ie": "i.e.", "etal": "et al.", "etc": "etc.", "cf": "cf.", "vs": "vs.", "wrt": "with respect to",
}  # fmt: skip
_ACCENTS = {
    "'": "\u0301", "`": "\u0300", "^": "\u0302", '"': "\u0308", "~": "\u0303", "=": "\u0304", ".": "\u0307",
    "c": "\u0327", "v": "\u030c", "H": "\u030b", "u": "\u0306", "k": "\u0328", "r": "\u030a", "d": "\u0323",
}  # fmt: skip

_PLAIN_RE = re.compile(r"[^\\{}$~\n\x00`']+")
_COMMAND_RE = re.compile(r"\\([A-Za-z@]+)\*?")
_BEGIN_DOC_RE = re.compile(r"\\begin\{document\}")
_END_DOC_RE = re.compile(r"\\end\{document\}")
_ENV_NAME_RE = re.compile(r"\s*\{([^{}\n]*)\}")
_CITE_CMD_RE = re.compile(r"[A-Za-z]*[cC]ite[A-Za-z]*")
_REF_CMD_RE = re.compile(r"(?!href)[A-Za-z]*[rR]ef(?:range)?")
_CAPTION_RE = re.compile(r"\\(?:caption|captionof\{[^}]*\}|subcaption)\*?(?=[\[{])")
_BLANK_LINE_RE = re.compile(r"\n[ \t]*\n")
_DATA_KEY_RE = re.compile(r"(?=[^{}]*[/_])[A-Za-z0-9._@/-]+")
_ACCENT_ARG_RE = re.compile(r"\s*(?:\{\s*(\\[ij]|[A-Za-z])?\s*\}|(\\[ij](?![A-Za-z])|[A-Za-z]))")
_COND_RE = re.compile(r"\\(newif\s*\\if[A-Za-z@]*|if[A-Za-z@]*|else|fi)(?![A-Za-z@])")
_BOLD_LEAD_RE = re.compile(r"\s*(?:\\textbf\s*\{|\{\s*\\(?:bf|bfseries)\b)")
_ITALIC_LEAD_RE = re.compile(r"\s*(?:\\(?:emph|textit)\s*\{|\{\s*\\(?:em|it|itshape)\b)")
_MACRO_DEF_RE = re.compile(
    r"\\(?:(?:re)?newcommand|providecommand|DeclareRobustCommand)\*?\s*\{?\s*\\([A-Za-z]+)\s*\}?\s*(?=\{)"
    r"|\\def\s*\\([A-Za-z]+)\s*(?=\{)"
)
_ENV_BODY_RE = re.compile(r"\s*\\(begin|end)\{([^{}]+)\}\s*")
_MACRO_FORMATTING_RE = re.compile(r"\\(?:text[a-z]{2}|emph|mbox|text|textnormal|rm|sc|bf|it|tt|xspace)(?![A-Za-z])|[{}]")
# Conditionals that take their branches as arguments instead of using \else and \fi.
_ARG_CONDITIONALS = frozenset({"ifthenelse", "iftoggle", "ifbool", "ifboolexpr", "ifdefempty"})


def _group_end(src: str, start: int, end: int) -> int:
    """Return the offset just past the bracket group opening at ``start``, or -1 if it never closes."""
    opening = src[start]
    closing = "}" if opening == "{" else "]"
    depth = 0
    i = start
    while i < end:
        ch = src[i]
        if ch == "\\":
            i += 2
            continue
        if opening == "[" and ch == "{":
            inner = _group_end(src, i, end)
            if inner == -1:
                return -1
            i = inner
            continue
        if ch == opening:
            depth += 1
        elif ch == closing:
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    return -1


def _collect_text_macros(src: str) -> dict[str, str]:
    """Find argument-free macros that stand for plain text, such as \\newcommand{\\sys}{FooDB\\xspace}."""
    macros: dict[str, str] = {}
    for m in _MACRO_DEF_RE.finditer(src):
        stop = _group_end(src, m.end(), len(src))
        if stop == -1:
            continue
        body = src[m.end() + 1 : stop - 1].replace("\x00", "")
        if "ensuremath" in body or "$" in body:
            macros[m.group(1) or m.group(2)] = _MATH_TOKEN
            continue
        text = _MACRO_FORMATTING_RE.sub("", body).replace("~", " ").replace("\\ ", " ").replace("\\%", "%")
        if "\\" not in text and "#" not in text and len(text) <= 80:
            macros[m.group(1) or m.group(2)] = " ".join(text.split())
    return macros


def _collect_env_shortcuts(src: str) -> tuple[dict[str, str], dict[str, list[str]]]:
    """Find shortcuts such as \\def\\be{\\begin{equation}} and \\def\\ee{\\end{equation}}."""
    opening: dict[str, str] = {}
    closing: dict[str, list[str]] = {}
    for m in _MACRO_DEF_RE.finditer(src):
        stop = _group_end(src, m.end(), len(src))
        env = _ENV_BODY_RE.fullmatch(src, m.end() + 1, stop - 1) if stop != -1 else None
        if env and env.group(2).rstrip("*") in _SKIP_ENVS:
            name = m.group(1) or m.group(2)
            if env.group(1) == "begin":
                opening[name] = env.group(2)
            else:
                closing.setdefault(env.group(2), []).append(name)
    return opening, closing


class _Walker:
    def __init__(self, text: str, path: str) -> None:
        self.raw = text
        self.src = blank_comments(text)
        self.lines = LineIndex(text)
        self.doc = Document(path=path, doc_format="latex", raw_text=text, lines=text.split("\n"))
        self.last_line = max(1, len(self.doc.lines) - (1 if text.endswith("\n") else 0))
        self.macros = _collect_text_macros(self.src)
        self.env_open, self.env_close = _collect_env_shortcuts(self.src)
        self.sections: list[Section] = []
        self.section = Section(title="Document", kind="body", level=0, line=1, end_line=self.last_line)
        self.lists: list[ListBlock] = []
        self.items: list[ListItem | None] = []
        self.kind: str | None = None  # set while reading a footnote or caption
        self.deferred: list[tuple[int, int, str]] = []
        self.buf: list[str] = []
        self.offs: list[int] = []

    # -- output ---------------------------------------------------------------------------------

    def add(self, text: str, offset: int) -> None:
        """Add generated text that stands for whatever is at ``offset``."""
        self.buf.append(text)
        self.offs.extend([offset] * len(text))

    def warn(self, offset: int, message: str) -> None:
        self.doc.warnings.append(f"{self.doc.path}:{self.lines.line_at(offset)}: {message}")

    def flush(self) -> None:
        """End the current paragraph, then read the footnotes and captions found inside it."""
        mapped = MappedText("".join(self.buf), self.offs)
        self.buf, self.offs = [], []
        kind = self.kind or ("list" if self.lists else "prose")
        para = build_paragraph(mapped, self.raw, self.lines, self.section.title, kind)
        if para is not None:
            self.section.paragraphs.append(para)
            if kind == "list" and self.items[-1] is not None:
                item = self.items[-1]
                item.clean_text = f"{item.clean_text} {para.text}".strip()
        pending, self.deferred = self.deferred, []
        outer = self.kind
        for start, end, sub_kind in pending:
            self.kind = sub_kind
            self.walk(start, end)
            self.flush()
        self.kind = outer

    def start_section(self, title: str, kind: str, level: int, offset: int) -> None:
        self.flush()
        line = self.lines.line_at(offset)
        cur = self.section
        if cur.paragraphs or cur.list_blocks:
            cur.end_line = max(cur.line, line - 1)
            self.sections.append(cur)
        self.section = Section(title=title, kind=kind, level=level, line=line, end_line=self.last_line)

    def plain(self, start: int, end: int) -> str:
        """Render a source range as clean text without adding it to the document."""
        saved = self.buf, self.offs, self.deferred, self.doc.citations, self.doc.code_tokens
        self.buf, self.offs, self.deferred = [], [], []
        self.doc.citations, self.doc.code_tokens = [], []
        self.walk(start, end)
        text = " ".join("".join(self.buf).replace(_CITE_TOKEN, "").split())
        self.buf, self.offs, self.deferred, self.doc.citations, self.doc.code_tokens = saved
        return text

    # -- input ----------------------------------------------------------------------------------

    def group(self, i: int, end: int, opening: str = "{") -> int:
        """End of the argument at ``i``, or -1 when there is no such argument."""
        while i < end and self.src[i] == "\x00":
            i += 1
        if i >= end or self.src[i] != opening:
            return -1
        stop = _group_end(self.src, i, end)
        if opening == "[" and stop != -1 and _BLANK_LINE_RE.search(self.src, i, stop):
            return -1
        return stop

    def skip_options(self, i: int, end: int) -> int:
        while (stop := self.group(i, end, "[")) != -1:
            i = stop
        return i

    def skip_arguments(self, i: int, end: int, limit: int = 99) -> int:
        """Skip optional arguments and up to ``limit`` braced ones."""
        i = self.skip_options(i, end)
        while limit > 0 and (stop := self.group(i, end)) != -1:
            i = self.skip_options(stop, end)
            limit -= 1
        return i

    def walk(self, i: int, end: int) -> None:
        src = self.src
        while i < end:
            m = _PLAIN_RE.match(src, i, end)
            if m:
                self.buf.append(m.group(0))
                self.offs.extend(range(i, m.end()))
                i = m.end()
                continue
            ch = src[i]
            if ch == "\\":
                i = self.command(i, end)
                continue
            if ch == "\n":
                line_start = self.lines.starts[self.lines.line_at(i) - 1]
                if self.raw[line_start:i].strip():
                    self.add(" ", i)
                else:
                    self.flush()
            elif ch == "$":
                i = self.dollar_math(i, end)
                continue
            elif ch == "~":
                self.add(" ", i)
            elif ch == "}":
                if src.startswith("{", i + 1):
                    self.add(" ", i)  # two arguments of an unknown macro
            elif ch in "`'":
                if src.startswith(ch * 2, i):
                    self.add('"', i)
                    i += 2
                    continue
                self.add("'", i)
            i += 1

    def math(self, start: int, stop: int, display: bool) -> int:
        # Multi-line display math separates blocks; short formulas are part of the sentence.
        if display and "\n" in self.src[start:stop]:
            self.flush()
        else:
            self.add(f" {_MATH_TOKEN} " if display else _MATH_TOKEN, start)
        return stop

    def dollar_math(self, i: int, end: int) -> int:
        delim = "$$" if self.src.startswith("$$", i) else "$"
        blank = _BLANK_LINE_RE.search(self.src, i, end)
        limit = blank.start() if blank else end
        if delim == "$$":
            limit = min(end, i + 5000)  # arrays inside display math may contain blank lines
        j = i + len(delim)
        while j < limit:
            if self.src[j] == "\\":
                j += 2
            elif self.src[j] == "{" and 0 < (stop := _group_end(self.src, j, limit)):
                j = stop  # \text{...} may contain its own $...$
            elif self.src.startswith(delim, j):
                return self.math(i, j + len(delim), delim == "$$")
            else:
                j += 1
        self.warn(i, "unbalanced $ ignored")
        return i + len(delim)

    def command(self, i: int, end: int) -> int:
        src = self.src
        m = _COMMAND_RE.match(src, i, end)
        if not m:
            return self.symbol(i, end)
        name, j = m.group(1), m.end()

        if name == "begin":
            return self.begin(i, j, end)
        if name == "end":
            return self.end_env(i, j, end)
        if name in ("verb", "lstinline"):
            return self.inline_verbatim(i, j, end)
        if name in _DEFINITION_CMDS:
            return self.definition(name, j, end)
        if name in _ARG_CONDITIONALS:
            cond = self.group(j, end)
            yes = self.group(cond, end) if cond != -1 else -1
            if yes == -1:
                return j
            self.walk(cond, yes)
            return self.skip_arguments(yes, end, 1)
        if name == "else" or name == "iffalse":
            return self.skip_branch(j, end)
        if name == "fi" or (name.startswith("if") and name != "iff"):
            return j

        if _CITE_CMD_RE.fullmatch(name) and name not in _DROP_CMDS:
            k = j
            while k < end and src[k] in " \t":
                k += 1
            first = self.skip_options(k, end)
            stop = self.group(first, end)
            if stop == -1:
                return j
            keys = src[first + 1 : stop - 1].replace("\x00", "")
            self.doc.citations.append((self.lines.line_at(i), " ".join(keys.split()), self.section.title))
            self.add(_CITE_TOKEN, i)
            return self.skip_arguments(stop, end) if name.endswith("s") else stop

        if name in ("url", "path", "nolinkurl"):
            stop = self.group(j, end)
            self.add("URL", i)
            return j if stop == -1 else stop
        if name == "hyperref":
            return self.skip_options(j, end)
        if _REF_CMD_RE.fullmatch(name) and (stop := self.group(j, end)) != -1:
            self.add("1", i)
            return self.skip_arguments(stop, end) if name.endswith("range") else stop

        if name in ("footnote", "footnotetext", "thanks", "caption", "captionof"):
            if name == "captionof":
                j = self.skip_arguments(j, end, 1)
            start = self.skip_options(j, end)
            stop = self.group(start, end)
            if stop == -1:
                return j
            self.deferred.append((start + 1, stop - 1, "caption" if "caption" in name else "footnote"))
            return stop

        if name in _SECTION_LEVELS or name in ("paragraph", "subparagraph"):
            start = self.skip_options(j, end)
            stop = self.group(start, end)
            if stop == -1:
                return j
            if name not in _SECTION_LEVELS:  # run-in heading
                self.flush()
                return stop
            title = self.plain(start + 1, stop - 1) or name.title()
            self.start_section(title, classify_section_kind(title), _SECTION_LEVELS[name], i)
            return self.skip_arguments(stop, end, 1) if name == "Sec" else stop
        if name == "abstract" and (stop := self.group(j, end)) != -1:
            self.start_section("Abstract", "abstract", 1, i)
            self.walk(j, stop)
            self.start_section("Body", "body", 0, stop)
            return stop
        if name == "par":
            self.flush()
            return j
        if name == "item" and self.lists:
            return self.item(i, j, end)

        if name in _DROP_CMDS:
            return self.skip_arguments(j, end)
        if name in ("vskip", "hskip", "kern"):
            length = re.compile(r"\s*-?[\d.]+\s*(?:pt|em|ex|cm|mm|in|bp|\\[a-z]+)").match(src, j, end)
            return length.end() if length else j
        if name == "texorpdfstring":
            stop = self.group(j, end)
            if stop == -1:
                return j
            self.walk(j, stop)
            return self.skip_arguments(stop, end, 1)
        if name in _SKIP_ARGS:
            j = self.skip_arguments(j, end, _SKIP_ARGS[name])
        if name in _CODE_CMDS:
            stop = self.group(j, end)
            if stop != -1:
                self.code_token(i, j + 1, stop - 1)
            return j
        if name in self.env_open:
            env = self.env_open[name]
            closers = [rf"\\{c}(?![A-Za-z])" for c in self.env_close.get(env, [])]
            closers.append(r"\\end\s*\{" + re.escape(env) + r"\}")
            if m := re.compile("|".join(closers)).search(src, j, end):
                self.flush()
                return m.end()
            return j
        if name in self.macros:
            self.add(self.macros[name], i)
            return j
        if name in _TEXT_MACROS:
            self.add(_TEXT_MACROS[name], i)
            return j
        if name in _FALLBACK_MACROS:
            self.add(_FALLBACK_MACROS[name], i)
            return j + 1 if src.startswith(".", j) else j
        if len(name) == 1 and name in _ACCENTS:
            return self.accent(name, i, j, end)

        k = self.skip_options(j, end)
        stop = self.group(k, end)
        if stop != -1:
            # Data macros such as \N{bench/repos} or \NP{rep/n}{?} stand for a number.
            if _DATA_KEY_RE.fullmatch(src, k + 1, stop - 1):
                self.add("10", i)
                return self.skip_arguments(stop, end, 1)
        elif name.isupper() and 2 <= len(name) <= 4:
            self.add("10", i)
        return k

    def symbol(self, i: int, end: int) -> int:
        """Handle a backslash followed by a non-letter."""
        ch = self.src[i + 1] if i + 1 < end else ""
        if ch in ("(", "["):
            close = self.src.find("\\)" if ch == "(" else "\\]", i + 2, end)
            if close == -1:
                self.warn(i, f"unbalanced \\{ch} ignored")
                return i + 2
            return self.math(i, close + 2, ch == "[")
        if ch == "\\":
            self.add(" ", i)
            j = i + 2
            if self.src.startswith("*", j):
                j += 1
            return self.skip_options(j, end)
        if ch and ch in _ACCENTS:
            return self.accent(ch, i, i + 2, end)
        if ch and ch in "%&_#$":
            self.buf.append(ch)
            self.offs.append(i + 1)
        elif ch and ch in "{}":
            self.add(ch, i)
        elif ch in (",", ";", ":", ">", " ", "\n"):
            self.add(" ", i)
        # \- \/ \! \@ produce nothing
        return min(i + 2, end)

    def accent(self, mark: str, i: int, j: int, end: int) -> int:
        m = _ACCENT_ARG_RE.match(self.src, j, end)
        if not m:
            return j
        base = (m.group(1) or m.group(2) or "").lstrip("\\")
        if base:
            self.add(unicodedata.normalize("NFC", base + _ACCENTS[mark])[0], i)
        return m.end()

    def code_token(self, offset: int, start: int, stop: int) -> None:
        token = self.src[start:stop].replace("\x00", "").replace("\\_", "_").strip()
        self.doc.code_spans.append((start, stop))
        if token:
            self.doc.code_tokens.append((self.lines.line_at(offset), token, self.section.title))

    def inline_verbatim(self, i: int, j: int, end: int) -> int:
        j = self.skip_options(j, end) if self.src.startswith("\\lst", i) else j
        if j >= end:
            return end
        delim = self.src[j]
        stop = self.group(j, end) - 1 if delim == "{" else self.src.find(delim, j + 1, end)
        if stop < 0:
            return j
        self.code_token(i, j + 1, stop)
        self.buf.append(self.src[j + 1 : stop])
        self.offs.extend(range(j + 1, stop))
        return stop + 1

    def definition(self, name: str, j: int, end: int) -> int:
        """Skip a macro definition so that its body is not read as prose."""
        if name in ("let", "newif"):
            m = re.compile(r"\s*\\[A-Za-z@]+(?:\s*=?\s*\\[A-Za-z@]+)?" if name == "let" else r"\s*\\[A-Za-z@]+").match(
                self.src, j, end
            )
            return m.end() if m else j
        m = re.compile(r"\s*(?:\{\s*\\[^{}]+\}|\\[A-Za-z@]+|\\.)[^{}\n]*").match(self.src, j, end)
        if not m:
            return j
        stop = self.group(m.end(), end)
        return m.end() if stop == -1 else stop

    def skip_branch(self, j: int, end: int) -> int:
        """Skip an inactive branch up to the matching \\else or \\fi."""
        depth = 0
        for m in _COND_RE.finditer(self.src, j, end):
            word = m.group(1)
            if word.startswith("newif"):
                continue
            if word == "fi":
                if depth == 0:
                    return m.end()
                depth -= 1
            elif word == "else":
                if depth == 0:
                    return m.end()
            elif word not in _ARG_CONDITIONALS and word != "iff":
                depth += 1
        self.warn(j, "conditional without \\fi")
        return j

    # -- environments ---------------------------------------------------------------------------

    def find_env_end(self, env: str, j: int, end: int) -> tuple[int, int]:
        """Return the (start, stop) of the matching \\end{env}, or (-1, -1)."""
        depth = 1
        for m in re.compile(r"\\(begin|end)\s*\{" + re.escape(env) + r"\}").finditer(self.src, j, end):
            if m.group(1) == "end":
                depth -= 1
            elif env.rstrip("*") not in _VERBATIM_ENVS:
                depth += 1
            if depth == 0:
                return m.start(), m.end()
        return -1, -1

    def begin(self, i: int, j: int, end: int) -> int:
        m = _ENV_NAME_RE.match(self.src, j, end)
        if not m:
            return j
        full, j = m.group(1).strip(), m.end()
        env = full.rstrip("*")
        if env in _SKIP_ENVS or env in _FLOAT_ENVS:
            body_end, stop = self.find_env_end(m.group(1), j, end)
            if stop == -1:
                self.warn(i, f"\\begin{{{full}}} is never closed; reading its contents as prose")
                return j
            if env in _SKIP_ENVS:
                self.flush()
            for cap in _CAPTION_RE.finditer(self.src, j, body_end):
                start = self.skip_options(cap.end(), body_end)
                cap_end = self.group(start, body_end)
                if cap_end != -1:
                    self.deferred.append((start + 1, cap_end - 1, "caption"))
            return stop
        if env == "abstract":
            self.start_section("Abstract", "abstract", 1, i)
            return j
        self.flush()
        if env in _LIST_ENVS:
            line = self.lines.line_at(i)
            self.lists.append(ListBlock(env_name=env, line=line, end_line=line, section=self.section.title))
            self.items.append(None)
        # \begin{theorem}[Name], \begin{minipage}{0.5\textwidth}, ...
        return self.skip_arguments(j, end)

    def end_env(self, i: int, j: int, end: int) -> int:
        m = _ENV_NAME_RE.match(self.src, j, end)
        if not m:
            return j
        env = m.group(1).strip().rstrip("*")
        if env == "abstract":
            self.start_section("Body", "body", 0, m.end())
            return m.end()
        self.flush()
        if env in _LIST_ENVS and self.lists:
            block = self.lists.pop()
            self.items.pop()
            block.end_line = self.lines.line_at(i)
            self.section.list_blocks.append(block)
        return m.end()

    def item(self, i: int, j: int, end: int) -> int:
        self.flush()
        label_end = self.group(j, end, "[")
        body = label_end if label_end != -1 else j
        bold = label_end != -1 and self.lists[-1].env_name == "description"
        if _BOLD_LEAD_RE.match(self.src, body, end):
            bold = True
        elif _ITALIC_LEAD_RE.match(self.src, body, end):
            # Italics are common for terms, so only "\emph{Label:} ..." counts as a label.
            stop = _group_end(self.src, self.src.index("{", body), end)
            tail = self.src[max(body, stop - 2) : stop + 1] if stop != -1 else ""
            bold = any(ch in tail for ch in ":.")
        line = self.lines.line_at(i)
        newline = self.src.find("\n", i, end)
        raw = self.src[i : newline if newline != -1 else end].strip()
        item = ListItem(line=line, raw_text=raw, clean_text="", has_bold_lead=bold)
        self.lists[-1].items.append(item)
        self.items[-1] = item
        return body

    # -- document -------------------------------------------------------------------------------

    def run(self) -> Document:
        start, end = 0, len(self.src)
        if m := _BEGIN_DOC_RE.search(self.src):
            start = m.end()
        if m := _END_DOC_RE.search(self.src, start):
            end = m.start()
        self.walk(start, end)
        self.flush()
        while self.lists:
            self.section.list_blocks.append(self.lists.pop())
            self.items.pop()
        if self.section.paragraphs or self.section.list_blocks or not self.sections:
            self.sections.append(self.section)
        self.doc.sections = self.sections
        return self.doc


def parse_latex(text: str, path: str = "<string>") -> Document:
    """Parse LaTeX source into a structured Document with accurate source positions."""
    return _Walker(text, path).run()
