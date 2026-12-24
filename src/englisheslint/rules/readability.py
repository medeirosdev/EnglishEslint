"""Human readability & rhythm rules: sentence length, burstiness, paragraph walls, FK grade, clause overload."""

from __future__ import annotations

import re

from englisheslint.config import LintConfig
from englisheslint.models import CodeInventory, Document, Issue, RuleMeta, Severity
from englisheslint.parsers.common import flesch_kincaid_grade, sentence_length_stats
from englisheslint.rules.base import BaseRule, make_excerpt

_SUBORDINATOR_RE = re.compile(
    r"\b(?:which|whereby|wherein|although|whereas|however|nevertheless|nonetheless|furthermore|moreover)\b",
    re.IGNORECASE,
)
_NUMBER_TOKEN_RE = re.compile(r"\b\d+(?:\.\d+)?%?")
_PAREN_GROUP_RE = re.compile(r"\([^()]*\)")


class LongSentenceRule(BaseRule):
    meta = RuleMeta(
        id="RD001",
        name="long-sentence",
        category="readability",
        default_severity=Severity.WARNING,
        description="Flags overly long sentences that overload working memory.",
        why="Academic prose becomes hard to parse when a single sentence exceeds ~28 words.",
        example_bad="Because the scheduler relies on a global lock that blocks concurrent workers whenever disk queues saturate under bursty traffic, tail latency spikes rapidly across all tenants.",
        example_good="The scheduler uses a global lock. When disk queues saturate under bursty traffic, this lock blocks concurrent workers and spikes tail latency.",
    )

    def check(
        self,
        doc: Document,
        config: LintConfig,
        severity: Severity,
        code_inventory: CodeInventory | None = None,
    ) -> list[Issue]:
        issues: list[Issue] = []
        for s in doc.sentences:
            wc = s.word_count
            if 0 < config.error_sentence_words < wc:
                eff_sev = Severity.ERROR if severity != Severity.INFO else Severity.WARNING
                issues.append(
                    Issue(
                        rule_id=self.meta.id,
                        severity=eff_sev,
                        line=s.line,
                        offset=s.start,
                        end_line=s.end_line,
                        section=s.section,
                        message=f"Very long sentence ({wc} words; max {config.max_sentence_words}).",
                        suggestion="Split into two or three clear sentences, each carrying one idea.",
                        excerpt=make_excerpt(s.text),
                    )
                )
            elif wc > config.max_sentence_words:
                issues.append(
                    Issue(
                        rule_id=self.meta.id,
                        severity=severity,
                        line=s.line,
                        offset=s.start,
                        end_line=s.end_line,
                        section=s.section,
                        message=f"Long sentence ({wc} words; target <= {config.max_sentence_words}).",
                        suggestion="Trim filler words or split into two shorter sentences.",
                        excerpt=make_excerpt(s.text),
                    )
                )
        return issues


class LowBurstinessRule(BaseRule):
    meta = RuleMeta(
        id="RD002",
        ai_pattern=True,
        name="monotonous-sentence-rhythm",
        category="readability",
        default_severity=Severity.WARNING,
        description="Flags uniform sentence lengths (low burstiness) characteristic of LLM output.",
        why="Human writers naturally alternate short punchy sentences (7-12 words) with medium explanations (18-24 words). Uniform rhythm feels robotic.",
        example_bad="Six consecutive sentences of 18-21 words each with identical pacing.",
        example_good="Mix short direct claims (8-12 words) with fuller explanatory sentences (18-24 words).",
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
            prose_sents = [s for s in sec.sentences if s.kind == "prose" and s.word_count >= 3]
            if len(prose_sents) < 5:
                continue
            mean, std = sentence_length_stats(prose_sents)
            # Crisp short-sentence sections (<14w avg) only trigger when rhythm is extremely flat
            effective_min_std = config.min_burstiness_std if mean >= 14.0 else min(2.4, config.min_burstiness_std)
            if std < effective_min_std:
                min_len = min(s.word_count for s in prose_sents)
                max_len = max(s.word_count for s in prose_sents)
                issues.append(
                    Issue(
                        rule_id=self.meta.id,
                        severity=severity,
                        line=sec.line,
                        end_line=sec.end_line,
                        section=sec.title,
                        message=(
                            f'Monotonous sentence rhythm in "{sec.title}" '
                            f"(std={std:.1f}, range={min_len}-{max_len} words, avg={mean:.1f}; target std >= {config.min_burstiness_std})."
                        ),
                        suggestion="Vary sentence length: add shorter direct sentences (8-12 words) to break uniform pacing.",
                    )
                )
        return issues


class WallOfTextRule(BaseRule):
    meta = RuleMeta(
        id="RD003",
        name="paragraph-wall-of-text",
        category="readability",
        default_severity=Severity.WARNING,
        description="Flags overly dense paragraphs that exhaust human readers.",
        why="Breaking prose into focused 60-130 word paragraphs (one main claim per paragraph) makes papers much easier to read.",
        example_bad="A 220-word paragraph combining problem statement, related work, and method details.",
        example_good="Split into two focused paragraphs, each opening with a clear topic sentence.",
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
            # Abstracts are normally single paragraphs and handled by SC001
            if sec.kind == "abstract":
                continue
            for para in sec.paragraphs:
                if para.kind != "prose":
                    continue
                if para.word_count > config.max_paragraph_words or len(para.sentences) > config.max_paragraph_sentences:
                    issues.append(
                        Issue(
                            rule_id=self.meta.id,
                            severity=severity,
                            line=para.line,
                            offset=para.start,
                            end_line=para.end_line,
                            section=sec.title,
                            message=(
                                f"Dense paragraph ({para.word_count} words, {len(para.sentences)} sentences; "
                                f"limit: {config.max_paragraph_words} words / {config.max_paragraph_sentences} sentences)."
                            ),
                            suggestion="Split into two focused paragraphs with one clear claim each.",
                            excerpt=make_excerpt(para.text),
                        )
                    )
        return issues


class ReadabilityCeilingRule(BaseRule):
    meta = RuleMeta(
        id="RD004",
        name="readability-ceiling",
        category="readability",
        default_severity=Severity.WARNING,
        description="Flags sections whose Flesch-Kincaid Grade Level exceeds the target academic clarity ceiling.",
        why="Even strong peer-reviewed papers are easier to read and cite when prose stays around Grade 11-14 instead of impenetrable Grade 18+ jargon.",
        example_bad="Dense polysyllabic clauses pushing section readability to Grade 19.",
        example_good="Shorter sentences and everyday verbs keeping readability around Grade 11-14.",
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
            prose_sents = [s for s in sec.sentences if s.kind == "prose"]
            wc = sum(s.word_count for s in prose_sents)
            if wc < 35 or len(prose_sents) < 3:
                continue
            fk = flesch_kincaid_grade(prose_sents)
            if fk > config.max_fk_grade:
                issues.append(
                    Issue(
                        rule_id=self.meta.id,
                        severity=severity,
                        line=sec.line,
                        end_line=sec.end_line,
                        section=sec.title,
                        message=(
                            f'Section "{sec.title}" is overly dense '
                            f"(Flesch-Kincaid Grade {fk:.1f}; limit <= {config.max_fk_grade:.1f})."
                        ),
                        suggestion="Shorten sentences and replace heavy Latinate nouns with direct verbs.",
                    )
                )
        return issues


class ClauseOverloadRule(BaseRule):
    meta = RuleMeta(
        id="RD005",
        name="clause-overload",
        category="readability",
        default_severity=Severity.INFO,
        description="Flags sentences packed with too many nested clauses and commas.",
        why="Sentences with 4+ commas or stacked subordinate clauses force readers to re-read to find the main verb.",
        example_bad="The method, which relies on caching, although effective in small trials, degrades, however, when memory fills.",
        example_good="The method relies on caching and works well in small trials, but it degrades once memory fills.",
    )

    def check(
        self,
        doc: Document,
        config: LintConfig,
        severity: Severity,
        code_inventory: CodeInventory | None = None,
    ) -> list[Issue]:
        issues: list[Issue] = []
        for s in doc.sentences:
            if s.word_count < 14:
                continue
            commas = s.text.count(",")
            semicolons = s.text.count(";")
            subords = len(_SUBORDINATOR_RE.findall(s.text))
            if commas >= config.max_commas_per_sentence or (commas + semicolons >= 4 and subords >= 2):
                issues.append(
                    Issue(
                        rule_id=self.meta.id,
                        severity=severity,
                        line=s.line,
                        offset=s.start,
                        end_line=s.end_line,
                        section=s.section,
                        message=f"Heavy clause nesting ({commas} commas, {subords} subordinators in {s.word_count} words).",
                        suggestion="Flatten nested clauses or split into two direct sentences.",
                        excerpt=make_excerpt(s.text),
                    )
                )
        return issues


class SemicolonChainingRule(BaseRule):
    meta = RuleMeta(
        id="RD006",
        name="semicolon-chaining",
        category="readability",
        default_severity=Severity.WARNING,
        description="Flags sentences glued together with multiple semicolons instead of clean periods.",
        why="Chaining 3+ independent clauses with semicolons compresses text for page limits at the expense of human comprehension.",
        example_bad="Method A caught 70%; method B caught 52%; neither difference was significant after correction.",
        example_good="Method A caught 70% and method B caught 52%. Neither difference was significant after correction.",
    )

    def check(
        self,
        doc: Document,
        config: LintConfig,
        severity: Severity,
        code_inventory: CodeInventory | None = None,
    ) -> list[Issue]:
        issues: list[Issue] = []
        for s in doc.sentences:
            semicolons = s.text.count(";")
            if semicolons >= 2 or (semicolons == 1 and s.word_count > config.max_sentence_words + 6):
                issues.append(
                    Issue(
                        rule_id=self.meta.id,
                        severity=severity,
                        line=s.line,
                        offset=s.start,
                        end_line=s.end_line,
                        section=s.section,
                        message=f"Semicolon chaining ({semicolons} semicolon(s) in a {s.word_count}-word sentence).",
                        suggestion="Replace semicolons with periods so each claim stands as its own crisp sentence.",
                        excerpt=make_excerpt(s.text),
                    )
                )
        return issues


def _has_nested_parens(text: str) -> bool:
    depth = 0
    for ch in text:
        if ch == "(":
            depth += 1
            if depth >= 2:
                return True
        elif ch == ")" and depth > 0:
            depth -= 1
    return False


class ParentheticalOverloadRule(BaseRule):
    meta = RuleMeta(
        id="RD007",
        name="parenthetical-overload",
        category="readability",
        default_severity=Severity.WARNING,
        description="Flags nested parentheses, stacked parentheticals, or bloated (>18-word) parenthetical asides.",
        why="Long or nested parentheticals force readers to hold an interrupted main clause in memory while parsing side details.",
        example_bad="The agent (running in a sandbox with model A at low effort (November 2026) and no network) edited files.",
        example_good="The sandboxed agent edited files using model A at low effort. We disabled network access in all runs.",
    )

    def check(
        self,
        doc: Document,
        config: LintConfig,
        severity: Severity,
        code_inventory: CodeInventory | None = None,
    ) -> list[Issue]:
        issues: list[Issue] = []
        for s in doc.sentences:
            if "(" not in s.text:
                continue
            nested = _has_nested_parens(s.text)
            groups = _PAREN_GROUP_RE.findall(s.text)
            longest_words = max((len(g.split()) for g in groups), default=0)
            if nested:
                issues.append(
                    Issue(
                        rule_id=self.meta.id,
                        severity=severity,
                        line=s.line,
                        offset=s.start,
                        end_line=s.end_line,
                        section=s.section,
                        message="Nested parentheses detected inside a single sentence.",
                        suggestion="Unpack nested parenthetical details into a separate sentence or table footnote.",
                        excerpt=make_excerpt(s.text),
                    )
                )
            elif longest_words >= 18:
                issues.append(
                    Issue(
                        rule_id=self.meta.id,
                        severity=severity,
                        line=s.line,
                        offset=s.start,
                        end_line=s.end_line,
                        section=s.section,
                        message=f"Long parenthetical aside ({longest_words} words inside parentheses).",
                        suggestion="Move this aside into its own follow-up sentence so the main clause reads cleanly.",
                        excerpt=make_excerpt(s.text),
                    )
                )
            elif len(groups) >= 3:
                issues.append(
                    Issue(
                        rule_id=self.meta.id,
                        severity=severity,
                        line=s.line,
                        offset=s.start,
                        end_line=s.end_line,
                        section=s.section,
                        message=f"Stacked parentheticals ({len(groups)} parenthetical blocks in one sentence).",
                        suggestion="Reduce inline asides to at most one per sentence or move details to a table.",
                        excerpt=make_excerpt(s.text),
                    )
                )
        return issues


class StatDumpingRule(BaseRule):
    meta = RuleMeta(
        id="RD008",
        name="stat-dumping-in-prose",
        category="readability",
        default_severity=Severity.WARNING,
        description="Flags single prose sentences overloaded with 5+ numeric values, percentages, or statistics.",
        why="Packing a whole results table into one prose sentence makes papers exhausting to read. Put numbers in tables and state the takeaway in prose.",
        example_bad="Method A got 72% vs 51% on set 1, 68% vs 44% on set 2, and 61% vs 58% on set 3 (p=0.14).",
        example_good="Method A beat coverage across all three sets (Table 1), with the largest gain on new-code mutants (68% vs. 44%).",
    )

    def check(
        self,
        doc: Document,
        config: LintConfig,
        severity: Severity,
        code_inventory: CodeInventory | None = None,
    ) -> list[Issue]:
        issues: list[Issue] = []
        for s in doc.sentences:
            nums = _NUMBER_TOKEN_RE.findall(s.text)
            if len(nums) >= 6:
                issues.append(
                    Issue(
                        rule_id=self.meta.id,
                        severity=severity,
                        line=s.line,
                        offset=s.start,
                        end_line=s.end_line,
                        section=s.section,
                        message=f"Table-in-a-sentence: {len(nums)} numeric values packed into one sentence.",
                        suggestion="Keep full statistics in a table and report only the 1-2 headline numbers in this sentence.",
                        excerpt=make_excerpt(s.text),
                    )
                )
        return issues
