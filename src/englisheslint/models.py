"""Core data models for EnglishEslint."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

from englisheslint.source import SourceFile


class Severity(str, Enum):
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"

    @property
    def penalty(self) -> float:
        if self is Severity.ERROR:
            return 5.0
        if self is Severity.WARNING:
            return 2.5
        return 0.75


@dataclass(frozen=True)
class RuleMeta:
    id: str
    name: str
    category: str
    default_severity: Severity
    description: str
    why: str
    example_bad: str = ""
    example_good: str = ""
    ai_pattern: bool = False  # counts toward the AI-pattern score instead of the clarity score


@dataclass
class Fix:
    """A replacement of ``text[start:end]``. Offsets refer to the file named by the issue."""

    start: int
    end: int
    replacement: str


@dataclass
class Issue:
    rule_id: str
    severity: Severity
    line: int
    message: str
    suggestion: str = ""
    excerpt: str = ""
    section: str = ""
    end_line: int | None = None
    column: int | None = None
    offset: int | None = None  # position of the issue in Document.raw_text
    match: str = ""  # exact text that triggered a lexical rule
    fix: Fix | None = None
    group: str = "clarity"  # "ai" or "clarity": the score this issue counts toward
    doc_offset: int | None = None  # like offset, but in Document.raw_text after \\input expansion
    path: str = ""  # differs from the report path when the issue is in an \\input file

    def to_dict(self) -> dict:
        return {
            "rule_id": self.rule_id,
            "group": self.group,
            "path": self.path,
            "fixable": self.fix is not None,
            "severity": self.severity.value,
            "line": self.line,
            "end_line": self.end_line or self.line,
            "column": self.column,
            "section": self.section,
            "message": self.message,
            "suggestion": self.suggestion,
            "excerpt": self.excerpt,
        }


@dataclass
class Sentence:
    text: str
    raw_text: str
    line: int
    end_line: int
    words: list[str]
    section: str = ""
    has_citation: bool = False
    kind: str = "prose"  # prose, list, footnote, caption
    offsets: list[int] = field(default_factory=list, repr=False)  # raw_text offset of each character

    @property
    def is_list_item(self) -> bool:
        return self.kind == "list"

    @property
    def start(self) -> int | None:
        return self.offsets[0] if self.offsets else None

    @property
    def word_count(self) -> int:
        return len(self.words)


@dataclass
class Paragraph:
    text: str
    raw_text: str
    line: int
    end_line: int
    sentences: list[Sentence] = field(default_factory=list)
    section: str = ""
    kind: str = "prose"

    @property
    def is_list_item(self) -> bool:
        return self.kind == "list"

    @property
    def start(self) -> int | None:
        return self.sentences[0].start if self.sentences else None

    @property
    def word_count(self) -> int:
        return sum(s.word_count for s in self.sentences)


@dataclass
class ListItem:
    line: int
    raw_text: str
    clean_text: str
    has_bold_lead: bool = False


@dataclass
class ListBlock:
    env_name: str
    line: int
    end_line: int
    items: list[ListItem] = field(default_factory=list)
    section: str = ""

    @property
    def bold_lead_count(self) -> int:
        return sum(1 for item in self.items if item.has_bold_lead)


@dataclass
class Section:
    title: str
    kind: str  # abstract, introduction, related_work, methodology, results, discussion, conclusion, body
    level: int
    line: int
    end_line: int
    paragraphs: list[Paragraph] = field(default_factory=list)
    list_blocks: list[ListBlock] = field(default_factory=list)

    @property
    def sentences(self) -> list[Sentence]:
        result: list[Sentence] = []
        for p in self.paragraphs:
            result.extend(p.sentences)
        return result

    @property
    def word_count(self) -> int:
        return sum(p.word_count for p in self.paragraphs)


@dataclass
class CodeInventory:
    files: list[str] = field(default_factory=list)
    symbols: set[str] = field(default_factory=set)
    by_file: dict[str, set[str]] = field(default_factory=dict)

    @property
    def is_empty(self) -> bool:
        return len(self.files) == 0


@dataclass
class FloatEnv:
    env: str
    offset: int
    labels: list[str]


@dataclass
class LatexReferences:
    """Cross-reference data of a complete LaTeX document. Offsets refer to Document.raw_text."""

    labels: dict[str, int] = field(default_factory=dict)
    references: list[tuple[str, int]] = field(default_factory=list)
    floats: list[FloatEnv] = field(default_factory=list)
    citations: list[tuple[str, int]] = field(default_factory=list)
    bibliography: set[str] | None = None  # lower-case keys, or None when it could not be read
    missing_bibliographies: list[str] = field(default_factory=list)
    external: bool = False  # labels are imported from another document


@dataclass
class Document:
    path: str
    doc_format: str  # latex, markdown, text
    raw_text: str
    lines: list[str]
    sections: list[Section] = field(default_factory=list)
    code_tokens: list[tuple[int, str, str]] = field(default_factory=list)  # (line, token, section)
    citations: list[tuple[int, str, str]] = field(default_factory=list)  # (line, citation, section)
    code_spans: list[tuple[int, int]] = field(default_factory=list)  # raw_text ranges of inline code
    files: list[SourceFile] = field(default_factory=list)
    line_map: list[tuple[int, int, int]] = field(default_factory=list)  # see source.ExpandedSource
    warnings: list[str] = field(default_factory=list)
    references: LatexReferences | None = None

    def is_code(self, offset: int) -> bool:
        """True when the source offset lies inside inline code such as \\texttt{...}."""
        return any(a <= offset < b for a, b in self.code_spans)

    @property
    def paragraphs(self) -> list[Paragraph]:
        result: list[Paragraph] = []
        for s in self.sections:
            result.extend(s.paragraphs)
        return result

    @property
    def sentences(self) -> list[Sentence]:
        result: list[Sentence] = []
        for s in self.sections:
            result.extend(s.sentences)
        return result

    @property
    def list_blocks(self) -> list[ListBlock]:
        result: list[ListBlock] = []
        for s in self.sections:
            result.extend(s.list_blocks)
        return result


@dataclass
class SectionStats:
    title: str
    kind: str
    word_count: int
    sentence_count: int
    avg_sentence_length: float
    sentence_length_std: float
    fk_grade: float
    issue_count: int

    def to_dict(self) -> dict:
        return {
            "title": self.title,
            "kind": self.kind,
            "word_count": self.word_count,
            "sentence_count": self.sentence_count,
            "avg_sentence_length": round(self.avg_sentence_length, 2),
            "sentence_length_std": round(self.sentence_length_std, 2),
            "fk_grade": round(self.fk_grade, 2),
            "issue_count": self.issue_count,
        }


@dataclass
class LintReport:
    path: str
    doc_format: str
    profile: str
    ai_score: int
    ai_threshold: int
    clarity_score: int
    clarity_threshold: int
    passed: bool
    issues: list[Issue]
    word_count: int
    sentence_count: int
    paragraph_count: int
    avg_sentence_length: float
    sentence_length_std: float
    fk_grade: float
    section_stats: list[SectionStats] = field(default_factory=list)
    code_files_checked: int = 0
    code_symbols_matched: int = 0
    warnings: list[str] = field(default_factory=list)
    suppressed_count: int = 0  # silenced by englisheslint-disable comments
    filtered_count: int = 0  # hidden by --baseline or --diff
    files: list[SourceFile] = field(default_factory=list, repr=False)

    document: Document | None = field(default=None, repr=False)

    @property
    def score(self) -> int:
        """The lower of the two scores."""
        return min(self.ai_score, self.clarity_score)

    @property
    def is_empty(self) -> bool:
        return self.word_count == 0

    @property
    def error_count(self) -> int:
        return sum(1 for i in self.issues if i.severity is Severity.ERROR)

    @property
    def warning_count(self) -> int:
        return sum(1 for i in self.issues if i.severity is Severity.WARNING)

    @property
    def info_count(self) -> int:
        return sum(1 for i in self.issues if i.severity is Severity.INFO)

    def to_dict(self) -> dict:
        return {
            "path": self.path,
            "format": self.doc_format,
            "profile": self.profile,
            "score": self.score,
            "scores": {
                "ai_patterns": {"score": self.ai_score, "threshold": self.ai_threshold},
                "clarity": {"score": self.clarity_score, "threshold": self.clarity_threshold},
            },
            "passed": self.passed,
            "counts": {
                "errors": self.error_count,
                "warnings": self.warning_count,
                "info": self.info_count,
                "total": len(self.issues),
                "suppressed": self.suppressed_count,
                "filtered": self.filtered_count,
            },
            "metrics": {
                "word_count": self.word_count,
                "sentence_count": self.sentence_count,
                "paragraph_count": self.paragraph_count,
                "avg_sentence_length": round(self.avg_sentence_length, 2),
                "sentence_length_std": round(self.sentence_length_std, 2),
                "fk_grade": round(self.fk_grade, 2),
                "code_files_checked": self.code_files_checked,
                "code_symbols_matched": self.code_symbols_matched,
            },
            "sections": [s.to_dict() for s in self.section_stats],
            "warnings": self.warnings,
            "issues": [i.to_dict() for i in self.issues],
        }
