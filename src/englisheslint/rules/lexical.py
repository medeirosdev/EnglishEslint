"""Lexical rules: AI clichés, openings, weak hedges, zombie nouns, C2 inflation, hype, register."""

from __future__ import annotations

import re
from dataclasses import dataclass

from englisheslint.config import LintConfig
from englisheslint.fixes import suggest_fix
from englisheslint.lexicons.academic_data import (
    AI_CLICHES,
    AI_OPENINGS,
    ALSO_HUMAN,
    CONTRACTIONS_RE_PATTERN,
    EMPTY_INTENSIFIERS,
    INFLATED_WORDS,
    INFORMAL_PHRASES,
    LEGITIMATE_CONTEXTS,
    OVERUSED_BY_AI,
    WEAK_HEDGES,
    ZOMBIE_NOUNS,
)
from englisheslint.models import CodeInventory, Document, Issue, RuleMeta, Sentence, Severity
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


_FIRST_WORD_RE = re.compile(r"[a-z]+")


def _first_word(phrase: str) -> str | None:
    """The first plain word of a phrase, or None when the phrase starts with something else."""
    m = _FIRST_WORD_RE.match(phrase.lower())
    return m.group(0) if m else None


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

    # Most sentences hold none of the phrases, and a set of words settles that faster than the patterns do
    first_words = [(_first_word(entry[1]), entry) for entry in patterns]
    for sentence in doc.sentences:
        present = set(_FIRST_WORD_RE.findall(sentence.text.lower()))
        candidates = [entry for word, entry in first_words if word is None or word in present]
        if not candidates:
            continue
        claimed_spans = [m.span() for regex, _, _ in claimed_by or () for m in regex.finditer(sentence.text)]
        for regex, phrase, suggestion in candidates:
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


# AI001 and AI007 look at the same thing: how many different stock phrases stand within 200 words
STACK_WINDOW = 200
STACK_WARNING = 3
# (words in the document, phrases for an error): the more windows a text has, the easier one of them fills up by chance
STACK_ERRORS = ((300, 3), (1500, 4))
STACK_ERROR_LONG = 5


@dataclass
class _Hit:
    position: int  # words before the sentence, within its section
    name: str
    sentence: Sentence
    start: int
    text: str
    suggestion: str | None  # None for the AI001 phrases
    distinct: int = 1
    cliches: int = 0


def _stack_error_limit(doc: Document) -> int:
    words = sum(section.word_count for section in doc.sections)
    return next((limit for size, limit in STACK_ERRORS if words < size), STACK_ERROR_LONG)


def _stacked_phrases(doc: Document, config: LintConfig) -> list[_Hit]:
    """Find every stock phrase and count the different ones in the fullest window around it."""
    result: list[_Hit] = []
    for section in doc.sections:
        hits: list[_Hit] = []
        position = 0
        for sentence in section.sentences:
            claimed: list[tuple[int, int]] = []
            sources = (
                [(phrase, regex, None) for regex, phrase, _ in _CLICHE_PATTERNS],
                _OVERUSED_PATTERNS,
            )
            found: list[_Hit] = []
            for source in sources:
                for name, regex, suggestion in source:
                    if name in config.ignore_terms:
                        continue
                    for m in regex.finditer(sentence.text):
                        start, end = m.span()
                        if doc.is_code(sentence.offsets[start]) or m.group(0).lower() in config.ignore_terms:
                            continue
                        if any(start < b and a < end for a, b in claimed):
                            continue  # "nuanced understanding" is one phrase, not two
                        claimed.append((start, end))
                        found.append(_Hit(position, name, sentence, start, m.group(0), suggestion))
                        break
            hits.extend(sorted(found, key=lambda h: h.start))
            position += sentence.word_count

        for first, hit in enumerate(hits):
            group = [h for h in hits[first:] if h.position - hit.position <= STACK_WINDOW]
            distinct = len({h.name for h in group})
            cliches = len({h.name for h in group if h.suggestion is None})
            for member in group:
                member.distinct = max(member.distinct, distinct)
                member.cliches = max(member.cliches, cliches)
        result.extend(hits)
    return result


class AIClicheRule(BaseRule):
    meta = RuleMeta(
        id="AI001",
        ai_pattern=True,
        name="ai-cliche-vocabulary",
        category="lexical",
        default_severity=Severity.ERROR,
        description="Flags common LLM academic clichés. Those that people also use are only warnings when they stand alone.",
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
        issues = _scan_phrase_patterns(
            doc,
            config,
            self.meta.id,
            severity,
            _CLICHE_PATTERNS,
            "AI cliché",
            claimed_by=_compile_phrase_map(config.custom_banlist),
        )
        if self.meta.id in config.rule_overrides or not any(i.match.lower() in ALSO_HUMAN for i in issues):
            return issues
        limit = _stack_error_limit(doc)
        stacked = {
            hit.sentence.start
            for hit in _stacked_phrases(doc, config)
            if hit.suggestion is None and (hit.distinct >= limit or hit.cliches >= 2)
        }
        starts = {offset: s.start for s in doc.sentences for offset in s.offsets}
        for issue in issues:
            if issue.match.lower() in ALSO_HUMAN and starts.get(issue.offset) not in stacked:
                issue.severity = Severity.WARNING
        return issues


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
        why="Each phrase is normal on its own. Five or more within 200 words are rare in human papers and common in "
        "the text of current AI models.",
        example_bad="This interplay is crucial for scalable systems, highlighting the need for tailored strategies.",
        example_good="The cache policy cuts p99 latency by 31%, so smaller clusters can meet the same target.",
    )

    def check(
        self,
        doc: Document,
        config: LintConfig,
        severity: Severity,
        code_inventory: CodeInventory | None = None,
    ) -> list[Issue]:
        issues: list[Issue] = []
        limit = _stack_error_limit(doc)
        for hit in _stacked_phrases(doc, config):
            if hit.suggestion is None or hit.distinct < STACK_WARNING:  # AI001 reports its own phrases
                continue
            stacked = hit.distinct >= limit and severity is Severity.WARNING
            issues.append(
                Issue(
                    rule_id=self.meta.id,
                    severity=Severity.ERROR if stacked else severity,
                    line=hit.sentence.line,
                    offset=hit.sentence.offsets[hit.start],
                    end_line=hit.sentence.end_line,
                    section=hit.sentence.section,
                    match=hit.text,
                    message=f'Stock AI phrasing, {hit.distinct} such phrases close together: "{hit.text}"',
                    suggestion=f"Prefer: {hit.suggestion}",
                    excerpt=make_excerpt(hit.sentence.text),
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
