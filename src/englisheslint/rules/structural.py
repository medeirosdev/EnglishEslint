"""Structural AI pattern rules: formulaic contrasts, triads, em-dashes, transitions, passive clusters, conclusions."""

from __future__ import annotations

import re

from englisheslint.config import LintConfig
from englisheslint.lexicons.academic_data import (
    AI_CONCLUSIONS,
    CONTRAST_PATTERNS,
    IRREGULAR_PARTICIPLES,
    MECHANICAL_TRANSITIONS,
    STATIVE_ADJECTIVAL_PARTICIPLES,
    TRIAD_BUZZWORDS,
)
from englisheslint.models import CodeInventory, Document, Issue, RuleMeta, Severity
from englisheslint.rules.base import BaseRule, make_excerpt

_CONTRAST_RES = [(re.compile(pat, re.IGNORECASE), sug) for pat, sug in CONTRAST_PATTERNS]
_CONCLUSION_RES = [(re.compile(pat, re.IGNORECASE), sug) for pat, sug in AI_CONCLUSIONS]
_TRIAD_RE = re.compile(
    r"\b([a-z][a-z-]{2,}),\s+([a-z][a-z-]{2,}),?\s+and\s+([a-z][a-z-]{2,})\b",
    re.IGNORECASE,
)
_EM_DASH_RE = re.compile(r"(?:---|—)")
_TRANSITION_START_RE = re.compile(
    r"^(?:" + "|".join(re.escape(t) for t in MECHANICAL_TRANSITIONS) + r")\b[,]?",
    re.IGNORECASE,
)
_PASSIVE_RE = re.compile(
    r"\b(?:is|are|was|were|be|been|being)\s+(?:not\s+)?(?:[a-z]+ly\s+)?([a-z]+)\b",
    re.IGNORECASE,
)


def _is_passive_sentence(text: str) -> bool:
    for m in _PASSIVE_RE.finditer(text):
        participle = m.group(1).lower()
        if participle in STATIVE_ADJECTIVAL_PARTICIPLES:
            continue
        if participle in IRREGULAR_PARTICIPLES:
            return True
        if len(participle) >= 5 and participle.endswith("ed"):
            return True
    return False


class FormulaicContrastRule(BaseRule):
    meta = RuleMeta(
        id="ST001",
        ai_pattern=True,
        name="formulaic-ai-contrast",
        category="structural",
        default_severity=Severity.WARNING,
        description="Flags repetitive AI rhetorical contrasts ('It is not just X, it is Y', 'Not only... but also').",
        why="Formulaic binary contrasts are one of the strongest structural fingerprints of LLM prose.",
        example_bad="It is not just a faster cache; it is a fundamental rethinking of memory access.",
        example_good="This cache layout reduces L2 misses by 22% under random workloads.",
    )

    def check(
        self,
        doc: Document,
        config: LintConfig,
        severity: Severity,
        code_inventory: CodeInventory | None = None,
    ) -> list[Issue]:
        issues: list[Issue] = []
        for sentence in doc.sentences:
            for regex, suggestion in _CONTRAST_RES:
                if regex.search(sentence.text):
                    issues.append(
                        Issue(
                            rule_id=self.meta.id,
                            severity=severity,
                            line=sentence.line,
                            offset=sentence.start,
                            end_line=sentence.end_line,
                            section=sentence.section,
                            message="Formulaic AI contrast structure detected.",
                            suggestion=suggestion,
                            excerpt=make_excerpt(sentence.text),
                        )
                    )
                    break
        return issues


class EmptyTriadRule(BaseRule):
    meta = RuleMeta(
        id="ST002",
        ai_pattern=True,
        name="empty-rule-of-three",
        category="structural",
        default_severity=Severity.WARNING,
        description="Flags padded three-adjective buzzword lists ('robust, scalable, and efficient').",
        why="LLMs default to symmetrical three-item praise lists instead of stating concrete measured properties.",
        example_bad="The proposed architecture is robust, scalable, and efficient.",
        example_good="The architecture handles 12,000 requests/s at 8 ms p99 latency.",
    )

    def check(
        self,
        doc: Document,
        config: LintConfig,
        severity: Severity,
        code_inventory: CodeInventory | None = None,
    ) -> list[Issue]:
        issues: list[Issue] = []
        for sentence in doc.sentences:
            for m in _TRIAD_RE.finditer(sentence.text):
                w1, w2, w3 = m.group(1).lower(), m.group(2).lower(), m.group(3).lower()
                hits = sum(1 for w in (w1, w2, w3) if w in TRIAD_BUZZWORDS)
                if hits >= 2:
                    issues.append(
                        Issue(
                            rule_id=self.meta.id,
                            severity=severity,
                            line=sentence.line,
                            offset=sentence.start,
                            end_line=sentence.end_line,
                            section=sentence.section,
                            message=f'Buzzword rule-of-three padding: "{m.group(0)}"',
                            suggestion="Replace abstract adjectives with one or two concrete, measurable properties.",
                            excerpt=make_excerpt(sentence.text),
                        )
                    )
        return issues


class EmDashOveruseRule(BaseRule):
    meta = RuleMeta(
        id="ST003",
        name="em-dash-overuse",
        category="structural",
        default_severity=Severity.WARNING,
        description="Flags excessive use of em-dashes (--- or —) in prose.",
        why="Heavy em-dash usage is a hallmark of AI prose and breaks academic flow. Use periods, commas, or parentheses.",
        example_bad="The model—trained on small batches—converged fast—outperforming all baselines.",
        example_good="Trained on small batches, the model converged faster than all baselines.",
    )

    def check(
        self,
        doc: Document,
        config: LintConfig,
        severity: Severity,
        code_inventory: CodeInventory | None = None,
    ) -> list[Issue]:
        issues: list[Issue] = []
        total_dashes = 0
        total_words = 0

        for para in doc.paragraphs:
            total_words += para.word_count
            count = len(_EM_DASH_RE.findall(para.text))
            total_dashes += count
            if count > config.max_em_dashes_per_paragraph:
                issues.append(
                    Issue(
                        rule_id=self.meta.id,
                        severity=severity,
                        line=para.line,
                        offset=para.start,
                        end_line=para.end_line,
                        section=para.section,
                        message=f"Paragraph uses {count} em-dashes (limit: {config.max_em_dashes_per_paragraph}).",
                        suggestion="Replace em-dashes with commas, parentheses, or split into separate sentences.",
                        excerpt=make_excerpt(para.text),
                    )
                )

        if total_words >= 200:
            allowed = max(2, int((total_words / 500.0) * config.max_em_dashes_per_500_words + 0.999))
            if total_dashes > allowed and not issues:
                issues.append(
                    Issue(
                        rule_id=self.meta.id,
                        severity=severity,
                        line=1,
                        section="Document",
                        message=f"Document uses {total_dashes} em-dashes across {total_words} words (limit: {allowed}).",
                        suggestion="Reduce em-dash density; prefer periods and clean clause structure.",
                    )
                )
        return issues


class MechanicalTransitionRule(BaseRule):
    meta = RuleMeta(
        id="ST004",
        name="mechanical-transitions",
        category="structural",
        default_severity=Severity.WARNING,
        description="Flags stacked sentence/paragraph-initial mechanical transitions (Furthermore, Moreover, Additionally).",
        why="Starting consecutive sentences or paragraphs with additive signposts creates robotic rhythm.",
        example_bad="Furthermore, we test X. Moreover, we compare Y. Additionally, we log Z.",
        example_good="We also test X and compare it with Y, logging Z during each run.",
    )

    def check(
        self,
        doc: Document,
        config: LintConfig,
        severity: Severity,
        code_inventory: CodeInventory | None = None,
    ) -> list[Issue]:
        issues: list[Issue] = []
        limit = config.max_consecutive_transitions

        # 1. Consecutive sentences within a paragraph
        for para in doc.paragraphs:
            streak: list[tuple[int, str]] = []
            for s in para.sentences:
                m = _TRANSITION_START_RE.match(s.text)
                if m:
                    streak.append((s.line, m.group(0).rstrip(",")))
                else:
                    if len(streak) >= limit:
                        words = ", ".join(w for _, w in streak)
                        issues.append(
                            Issue(
                                rule_id=self.meta.id,
                                severity=severity,
                                line=streak[0][0],
                                end_line=streak[-1][0],
                                section=para.section,
                                message=f"Consecutive mechanical transitions ({words}).",
                                suggestion="Connect ideas through shared subjects and logic rather than stacking transitions.",
                                excerpt=make_excerpt(para.text),
                            )
                        )
                    streak = []
            if len(streak) >= limit:
                words = ", ".join(w for _, w in streak)
                issues.append(
                    Issue(
                        rule_id=self.meta.id,
                        severity=severity,
                        line=streak[0][0],
                        end_line=streak[-1][0],
                        section=para.section,
                        message=f"Consecutive mechanical transitions ({words}).",
                        suggestion="Connect ideas through shared subjects and logic rather than stacking transitions.",
                        excerpt=make_excerpt(para.text),
                    )
                )

        # 2. Consecutive paragraphs starting with mechanical transitions inside a section
        for sec in doc.sections:
            prose_paras = [p for p in sec.paragraphs if p.kind == "prose" and p.sentences]
            p_streak: list[tuple[int, str]] = []
            for p in prose_paras:
                m = _TRANSITION_START_RE.match(p.sentences[0].text)
                if m:
                    p_streak.append((p.line, m.group(0).rstrip(",")))
                else:
                    if len(p_streak) >= limit:
                        words = ", ".join(w for _, w in p_streak)
                        issues.append(
                            Issue(
                                rule_id=self.meta.id,
                                severity=severity,
                                line=p_streak[0][0],
                                end_line=p_streak[-1][0],
                                section=sec.title,
                                message=f"Consecutive paragraphs begin with mechanical transitions ({words}).",
                                suggestion="Open paragraphs with a concrete topic sentence instead of a canned connector.",
                            )
                        )
                    p_streak = []
            if len(p_streak) >= limit:
                words = ", ".join(w for _, w in p_streak)
                issues.append(
                    Issue(
                        rule_id=self.meta.id,
                        severity=severity,
                        line=p_streak[0][0],
                        end_line=p_streak[-1][0],
                        section=sec.title,
                        message=f"Consecutive paragraphs begin with mechanical transitions ({words}).",
                        suggestion="Open paragraphs with a concrete topic sentence instead of a canned connector.",
                    )
                )

        return issues


class PassiveClusterRule(BaseRule):
    meta = RuleMeta(
        id="ST005",
        name="passive-voice-cluster",
        category="structural",
        default_severity=Severity.WARNING,
        description="Flags clusters of 3+ consecutive passive-voice sentences.",
        why="Occasional passive voice is normal in methodology, but long passive chains hide agency and exhaust readers.",
        example_bad="Data was collected. Features were extracted. The model was trained.",
        example_good="We collected the dataset, extracted 14 features, and trained the model.",
    )

    def check(
        self,
        doc: Document,
        config: LintConfig,
        severity: Severity,
        code_inventory: CodeInventory | None = None,
    ) -> list[Issue]:
        issues: list[Issue] = []
        limit = config.max_consecutive_passive

        for para in doc.paragraphs:
            if para.kind != "prose":
                continue
            streak: list[int] = []
            for s in para.sentences:
                if _is_passive_sentence(s.text):
                    streak.append(s.line)
                else:
                    if len(streak) >= limit:
                        issues.append(
                            Issue(
                                rule_id=self.meta.id,
                                severity=severity,
                                line=streak[0],
                                end_line=streak[-1],
                                section=para.section,
                                message=f"{len(streak)} consecutive passive-voice sentences.",
                                suggestion="Rewrite at least one sentence in active voice with a clear subject ('We', 'The algorithm').",
                                excerpt=make_excerpt(para.text),
                            )
                        )
                    streak = []
            if len(streak) >= limit:
                issues.append(
                    Issue(
                        rule_id=self.meta.id,
                        severity=severity,
                        line=streak[0],
                        end_line=streak[-1],
                        section=para.section,
                        message=f"{len(streak)} consecutive passive-voice sentences.",
                        suggestion="Rewrite at least one sentence in active voice with a clear subject ('We', 'The algorithm').",
                        excerpt=make_excerpt(para.text),
                    )
                )
        return issues


class FormulaicConclusionRule(BaseRule):
    meta = RuleMeta(
        id="ST006",
        ai_pattern=True,
        name="formulaic-ai-conclusion",
        category="structural",
        default_severity=Severity.WARNING,
        description="Flags robotic AI conclusion openers and vague future-work clichés.",
        why="Strong conclusions summarize concrete findings and specific open questions without 'In conclusion, this paper has delved...'.",
        example_bad="In conclusion, this paper has explored caching and opens exciting avenues for future research.",
        example_good="Our caching policy cut median latency by 19%. Future work will test multi-node invalidation.",
    )

    def check(
        self,
        doc: Document,
        config: LintConfig,
        severity: Severity,
        code_inventory: CodeInventory | None = None,
    ) -> list[Issue]:
        issues: list[Issue] = []
        for sec in doc.sections:
            # Check conclusion sections or the final paragraph of the document
            is_target = sec.kind == "conclusion" or sec is doc.sections[-1]
            if not is_target:
                continue
            for sentence in sec.sentences:
                for regex, suggestion in _CONCLUSION_RES:
                    if regex.search(sentence.text):
                        issues.append(
                            Issue(
                                rule_id=self.meta.id,
                                severity=severity,
                                line=sentence.line,
                                offset=sentence.start,
                                end_line=sentence.end_line,
                                section=sentence.section,
                                message="Formulaic AI conclusion phrasing.",
                                suggestion=suggestion,
                                excerpt=make_excerpt(sentence.text),
                            )
                        )
                        break
        return issues
