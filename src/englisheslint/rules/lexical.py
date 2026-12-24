"""Lexical rules: AI clichés, openings, weak hedges, zombie nouns, C2 inflation, hype, register."""

from __future__ import annotations

import re

from englisheslint.config import LintConfig
from englisheslint.fixes import suggest_fix
from englisheslint.lexicons.academic_data import (
    AI_CLICHES,
    AI_OPENINGS,
    CONTRACTIONS_RE_PATTERN,
    EMPTY_INTENSIFIERS,
    INFLATED_WORDS,
    INFORMAL_PHRASES,
    LEGITIMATE_CONTEXTS,
    OVERUSED_BY_AI,
    WEAK_HEDGES,
    ZOMBIE_NOUNS,
)
from englisheslint.models import CodeInventory, Document, Issue, RuleMeta, Severity
from englisheslint.rules.base import BaseRule, make_excerpt


def _compile_phrase_map(phrase_map: dict[str, str]) -> list[tuple[re.Pattern, str, str]]:
    # Sort longest phrases first so multi-word clichés match before shorter substrings
    items = sorted(phrase_map.items(), key=lambda kv: len(kv[0]), reverse=True)
    return [
        (re.compile(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)", re.IGNORECASE), phrase, suggestion)
        for phrase, suggestion in items
    ]


_CLICHE_PATTERNS = _compile_phrase_map(AI_CLICHES)
_OPENING_PATTERNS = [(re.compile(pat, re.IGNORECASE), sug) for pat, sug in AI_OPENINGS]
_HEDGE_PATTERNS = _compile_phrase_map(WEAK_HEDGES)
_ZOMBIE_PATTERNS = _compile_phrase_map(ZOMBIE_NOUNS)
_INFLATED_PATTERNS = _compile_phrase_map(INFLATED_WORDS)
_INTENSIFIER_PATTERNS = _compile_phrase_map(EMPTY_INTENSIFIERS)
_INFORMAL_PATTERNS = _compile_phrase_map(INFORMAL_PHRASES)
_BANLIST_LABEL = "Banned phrase"
_CONTRACTION_RE = re.compile(CONTRACTIONS_RE_PATTERN, re.IGNORECASE)


_LEGITIMATE = {
    phrase: (re.compile(before, re.IGNORECASE), re.compile(after, re.IGNORECASE))
    for phrase, (before, after) in LEGITIMATE_CONTEXTS.items()
}


def _is_legitimate(phrase: str, text: str, start: int, end: int) -> bool:
    if phrase not in _LEGITIMATE:
        return False
    before, after = _LEGITIMATE[phrase]
    return bool(before.search(text[:start].rstrip()) or after.search(text[end:].lstrip()))


def _scan_phrase_patterns(
    doc: Document,
    config: LintConfig,
    rule_id: str,
    severity: Severity,
    patterns: list[tuple[re.Pattern, str, str]],
    label: str,
    claimed_by: list[tuple[re.Pattern, str, str]] | None = None,
) -> list[Issue]:
    """Flag every listed phrase, except in inline code or where ``claimed_by`` already matches."""
    issues: list[Issue] = []

    for sentence in doc.sentences:
        claimed_spans = [m.span() for regex, _, _ in claimed_by or () for m in regex.finditer(sentence.text)]
        for regex, phrase, suggestion in patterns:
            if phrase.lower() in config.ignore_terms:
                continue
            for m in regex.finditer(sentence.text):
                start, end = m.span()
                # Avoid double-flagging overlapping substrings
                if any(not (end <= cs or start >= ce) for cs, ce in claimed_spans):
                    continue
                claimed_spans.append((start, end))
                matched = m.group(0)
                if doc.is_code(sentence.offsets[start]):
                    continue
                if label != _BANLIST_LABEL and _is_legitimate(phrase, sentence.text, start, end):
                    continue
                issues.append(
                    Issue(
                        rule_id=rule_id,
                        severity=severity,
                        line=sentence.line,
                        offset=sentence.offsets[start],
                        end_line=sentence.end_line,
                        section=sentence.section,
                        message=f'{label}: "{matched}"',
                        suggestion=f"Prefer: {suggestion}",
                        match=matched,
                        fix=suggest_fix(sentence, start, end, doc.raw_text),
                        excerpt=make_excerpt(sentence.text),
                    )
                )
    return issues


class AIClicheRule(BaseRule):
    meta = RuleMeta(
        id="AI001",
        ai_pattern=True,
        name="ai-cliche-vocabulary",
        category="lexical",
        default_severity=Severity.ERROR,
        description="Flags common LLM academic clichés and buzzwords.",
        why="Words like 'delve into', 'tapestry', 'pivotal role', and 'paradigm shift' signal synthetic prose and dilute scientific precision.",
        example_bad="This paper delves into the intricate interplay of neural architectures.",
        example_good="This paper analyzes how layer width and depth interact in neural networks.",
    )

    def check(
        self,
        doc: Document,
        config: LintConfig,
        severity: Severity,
        code_inventory: CodeInventory | None = None,
    ) -> list[Issue]:
        return _scan_phrase_patterns(
            doc,
            config,
            self.meta.id,
            severity,
            _CLICHE_PATTERNS,
            "AI cliché",
            claimed_by=_compile_phrase_map(config.custom_banlist),
        )


class CustomBanlistRule(BaseRule):
    meta = RuleMeta(
        id="CB001",
        name="custom-banlist",
        category="lexical",
        default_severity=Severity.ERROR,
        description="Flags phrases listed under custom_banlist in the project configuration.",
        why="Every project has its own overused or imprecise terms. This rule works independently of AI001.",
        example_bad="A phrase from your custom_banlist, such as 'magic black box'.",
        example_good="The replacement you configured, such as 'unexplained model'.",
    )

    def check(
        self,
        doc: Document,
        config: LintConfig,
        severity: Severity,
        code_inventory: CodeInventory | None = None,
    ) -> list[Issue]:
        if not config.custom_banlist:
            return []
        patterns = _compile_phrase_map(config.custom_banlist)
        return _scan_phrase_patterns(doc, config, self.meta.id, severity, patterns, _BANLIST_LABEL)


class AIOpeningRule(BaseRule):
    meta = RuleMeta(
        id="AI002",
        ai_pattern=True,
        name="generic-ai-opening",
        category="lexical",
        default_severity=Severity.ERROR,
        description="Flags generic throat-clearing openings typical of AI-generated papers.",
        why="Phrases like 'In today's rapidly evolving landscape...' waste the reader's time before stating the research problem.",
        example_bad="In today's rapidly evolving digital landscape, software testing has become crucial.",
        example_good="Automated test suites miss 34% of concurrency bugs in distributed services.",
    )

    def check(
        self,
        doc: Document,
        config: LintConfig,
        severity: Severity,
        code_inventory: CodeInventory | None = None,
    ) -> list[Issue]:
        issues: list[Issue] = []
        for para in doc.paragraphs:
            if not para.sentences:
                continue
            first = para.sentences[0]
            for regex, suggestion in _OPENING_PATTERNS:
                m = regex.search(first.text)
                if m:
                    issues.append(
                        Issue(
                            rule_id=self.meta.id,
                            severity=severity,
                            line=first.line,
                            offset=first.start,
                            end_line=first.end_line,
                            section=first.section,
                            message=f'Generic AI opening: "{m.group(0)}"',
                            suggestion=suggestion,
                            excerpt=make_excerpt(first.text),
                        )
                    )
                    break
        return issues


_OVERUSED_PATTERNS = [
    (name, re.compile(rf"(?<!\w)(?:{pattern})(?!\w)", re.IGNORECASE), suggestion)
    for name, pattern, suggestion in OVERUSED_BY_AI
]


class OverusedPhrasingRule(BaseRule):
    meta = RuleMeta(
        id="AI007",
        name="stacked-ai-phrasing",
        ai_pattern=True,
        category="lexical",
        default_severity=Severity.WARNING,
        description="Flags stock phrases that AI overuses when several occur close together.",
        why="Each phrase is normal on its own. Two or more within 200 words are about ten times as common in AI "
        "abstracts as in human ones.",
        example_bad="This novel approach to caching provides valuable insights and has important implications.",
        example_good="The cache policy cuts p99 latency by 31%, so smaller clusters can meet the same target.",
    )

    WINDOW_WORDS = 200
    MIN_DISTINCT = 2
    ERROR_DISTINCT = 3

    def check(
        self,
        doc: Document,
        config: LintConfig,
        severity: Severity,
        code_inventory: CodeInventory | None = None,
    ) -> list[Issue]:
        issues: list[Issue] = []
        for section in doc.sections:
            hits = []  # (word position, name, sentence, match, suggestion)
            position = 0
            for sentence in section.sentences:
                for name, regex, suggestion in _OVERUSED_PATTERNS:
                    if name in config.ignore_terms:
                        continue
                    m = regex.search(sentence.text)
                    if m and not doc.is_code(sentence.offsets[m.start()]):
                        hits.append((position, name, sentence, m, suggestion))
                position += sentence.word_count

            # The size of the largest group of distinct phrases that each hit belongs to
            size = [0] * len(hits)
            for first in range(len(hits)):
                group = [i for i in range(first, len(hits)) if hits[i][0] - hits[first][0] <= self.WINDOW_WORDS]
                distinct = len({hits[i][1] for i in group})
                for i in group:
                    size[i] = max(size[i], distinct)

            for (_, _, sentence, m, suggestion), distinct in zip(hits, size):
                if distinct < self.MIN_DISTINCT:
                    continue
                stacked = distinct >= self.ERROR_DISTINCT and severity is Severity.WARNING
                issues.append(
                    Issue(
                        rule_id=self.meta.id,
                        severity=Severity.ERROR if stacked else severity,
                        line=sentence.line,
                        offset=sentence.offsets[m.start()],
                        end_line=sentence.end_line,
                        section=sentence.section,
                        match=m.group(0),
                        message=f'Stock AI phrasing, {distinct} such phrases close together: "{m.group(0)}"',
                        suggestion=f"Prefer: {suggestion}",
                        excerpt=make_excerpt(sentence.text),
                    )
                )
        return issues


class WeakHedgeRule(BaseRule):
    meta = RuleMeta(
        id="AI003",
        name="weak-academic-hedge",
        category="lexical",
        default_severity=Severity.WARNING,
        description="Flags empty signposting and wordy filler phrases.",
        why="Meta-phrases like 'It is worth noting that' add zero information and slow down human reading.",
        example_bad="It is worth noting that latency increased due to the fact that the cache was cold.",
        example_good="Latency increased because the cache was cold.",
    )

    def check(
        self,
        doc: Document,
        config: LintConfig,
        severity: Severity,
        code_inventory: CodeInventory | None = None,
    ) -> list[Issue]:
        return _scan_phrase_patterns(
            doc, config, self.meta.id, severity, _HEDGE_PATTERNS, "Wordy filler / weak hedge"
        )


class ZombieNounRule(BaseRule):
    meta = RuleMeta(
        id="AI004",
        name="zombie-nouns",
        category="lexical",
        default_severity=Severity.WARNING,
        description="Flags bloated verb+noun nominalizations where a direct verb is clearer.",
        why="Direct verbs make academic sentences shorter, sharper, and easier for non-native and expert readers alike.",
        example_bad="We conducted an evaluation of the scheduler to achieve an improvement in throughput.",
        example_good="We evaluated the scheduler to improve throughput.",
    )

    def check(
        self,
        doc: Document,
        config: LintConfig,
        severity: Severity,
        code_inventory: CodeInventory | None = None,
    ) -> list[Issue]:
        return _scan_phrase_patterns(
            doc, config, self.meta.id, severity, _ZOMBIE_PATTERNS, "Zombie noun construction"
        )


class InflatedVocabRule(BaseRule):
    meta = RuleMeta(
        id="AI005",
        name="inflated-vocabulary",
        category="lexical",
        default_severity=Severity.WARNING,
        description="Flags pompous C2/Latinate words when plain academic English is clearer.",
        why="Clear science uses simple verbs ('use', 'explain', 'improve') rather than inflated synonyms ('utilize', 'elucidate', 'ameliorate').",
        example_bad="We utilize this method to elucidate the aforementioned phenomenon.",
        example_good="We use this method to explain this phenomenon.",
    )

    def check(
        self,
        doc: Document,
        config: LintConfig,
        severity: Severity,
        code_inventory: CodeInventory | None = None,
    ) -> list[Issue]:
        return _scan_phrase_patterns(
            doc, config, self.meta.id, severity, _INFLATED_PATTERNS, "Inflated vocabulary"
        )


class EmptyIntensifierRule(BaseRule):
    meta = RuleMeta(
        id="AI006",
        name="empty-intensifiers-hype",
        category="lexical",
        default_severity=Severity.WARNING,
        description="Flags promotional hype and unquantified intensifiers.",
        why="Academic writing relies on evidence and measurements, not marketing adjectives like 'revolutionary' or 'dramatically'.",
        example_bad="Our groundbreaking model dramatically outperforms baselines.",
        example_good="Our model reduces error by 14.2% compared with the baseline.",
    )

    def check(
        self,
        doc: Document,
        config: LintConfig,
        severity: Severity,
        code_inventory: CodeInventory | None = None,
    ) -> list[Issue]:
        return _scan_phrase_patterns(
            doc, config, self.meta.id, severity, _INTENSIFIER_PATTERNS, "Unscientific hype / intensifier"
        )


class AcademicRegisterRule(BaseRule):
    meta = RuleMeta(
        id="AC001",
        name="academic-register",
        category="lexical",
        default_severity=Severity.WARNING,
        description="Flags informal contractions and colloquialisms in formal academic profiles.",
        why="Clear academic English stays readable without sliding into casual blog slang.",
        example_bad="We don't get rid of outliers because there are a lot of edge cases.",
        example_good="We do not remove outliers because many edge cases remain informative.",
    )

    def check(
        self,
        doc: Document,
        config: LintConfig,
        severity: Severity,
        code_inventory: CodeInventory | None = None,
    ) -> list[Issue]:
        issues: list[Issue] = []
        if not config.allow_contractions:
            for sentence in doc.sentences:
                for m in _CONTRACTION_RE.finditer(sentence.text):
                    if m.group(0).lower() in config.ignore_terms or doc.is_code(sentence.offsets[m.start()]):
                        continue
                    issues.append(
                        Issue(
                            rule_id=self.meta.id,
                            severity=severity,
                            line=sentence.line,
                            offset=sentence.offsets[m.start()],
                            end_line=sentence.end_line,
                            section=sentence.section,
                            match=m.group(0),
                            fix=suggest_fix(sentence, m.start(), m.end(), doc.raw_text),
                            message=f'Informal contraction in academic text: "{m.group(0)}"',
                            suggestion="Expand the contraction (e.g., 'do not', 'cannot', 'it is').",
                            excerpt=make_excerpt(sentence.text),
                        )
                    )
        issues.extend(
            _scan_phrase_patterns(
                doc, config, self.meta.id, severity, _INFORMAL_PATTERNS, "Colloquial phrase"
            )
        )
        return issues
