"""LaTeX and academic formatting rules: AI bold-lead lists, bullet overuse, ungrounded citations, typography."""

from __future__ import annotations

import re

from englisheslint.config import LintConfig
from englisheslint.lexicons.academic_data import VAGUE_LITERATURE_CLAIMS
from englisheslint.models import CodeInventory, Document, Fix, Issue, RuleMeta, Severity
from englisheslint.rules.base import BaseRule, make_excerpt

_VAGUE_CLAIM_RES = [re.compile(p, re.IGNORECASE) for p in VAGUE_LITERATURE_CLAIMS]
_LEAKED_MD_BOLD_RE = re.compile(r"\*\*[^*\n]{2,}\*\*")


class BoldLeadListRule(BaseRule):
    meta = RuleMeta(
        id="LX001",
        ai_pattern=True,
        name="ai-bold-lead-bullets",
        category="latex",
        default_severity=Severity.WARNING,
        description="Flags LLM-style bullet lists where items follow '\\item \\textbf{Label:} Explanation'.",
        why="Turning arguments into bold-prefixed bullet lists is one of the most recognizable AI patterns in academic papers.",
        example_bad="\\item \\textbf{Efficiency:} The system runs fast. \\item \\textbf{Scalability:} It scales well.",
        example_good="Write a connected academic paragraph explaining latency and scaling with concrete numbers.",
    )

    def check(
        self,
        doc: Document,
        config: LintConfig,
        severity: Severity,
        code_inventory: CodeInventory | None = None,
    ) -> list[Issue]:
        issues: list[Issue] = []
        for lb in doc.list_blocks:
            if lb.env_name == "description":
                continue  # labelled by design
            # Human papers often number a pair of labelled cases, so enumerate needs a third item
            minimum = 3 if lb.env_name == "enumerate" else 2
            if len(lb.items) >= minimum and lb.bold_lead_count >= 2:
                ratio = lb.bold_lead_count / len(lb.items)
                if ratio >= 0.6:
                    issues.append(
                        Issue(
                            rule_id=self.meta.id,
                            severity=severity,
                            line=lb.line,
                            end_line=lb.end_line,
                            section=lb.section,
                            message=(
                                f"AI bold-lead bullet pattern ({lb.bold_lead_count}/{len(lb.items)} items "
                                f"in {lb.env_name} start with bold labels)."
                            ),
                            suggestion="Convert this bullet list into cohesive academic prose (keep bullets only for genuine enumerations).",
                        )
                    )
        return issues


class ExcessiveBulletListsRule(BaseRule):
    meta = RuleMeta(
        id="LX002",
        name="excessive-bullet-lists",
        category="latex",
        default_severity=Severity.WARNING,
        description="Flags sections dominated by bullet lists instead of connected academic paragraphs.",
        why="Academic articles communicate reasoning through paragraphs; bullet-heavy sections read like slide decks or AI summaries.",
        example_bad="A section where 70% of the words live inside itemize blocks.",
        example_good="Use connected paragraphs and reserve lists for explicit hypotheses, steps, or contributions.",
    )

    def check(
        self,
        doc: Document,
        config: LintConfig,
        severity: Severity,
        code_inventory: CodeInventory | None = None,
    ) -> list[Issue]:
        if config.allow_heavy_lists:
            return []
        issues: list[Issue] = []
        for sec in doc.sections:
            if len(sec.list_blocks) == 0:
                continue
            list_words = sum(p.word_count for p in sec.paragraphs if p.is_list_item)
            total_words = sec.word_count
            if total_words >= 50 and (list_words / total_words) > 0.50:
                pct = int(round(100 * list_words / total_words))
                issues.append(
                    Issue(
                        rule_id=self.meta.id,
                        severity=severity,
                        line=sec.list_blocks[0].line,
                        end_line=sec.list_blocks[-1].end_line,
                        section=sec.title,
                        message=f'Section "{sec.title}" is {pct}% bullet list content.',
                        suggestion="Integrate list items into structured paragraphs so arguments flow logically.",
                    )
                )
        return issues


class UngroundedCitationRule(BaseRule):
    meta = RuleMeta(
        id="LX003",
        name="ungrounded-literature-claim",
        category="latex",
        default_severity=Severity.WARNING,
        description="Flags vague literature claims ('Recent studies show...') without a citation.",
        why="AI frequently writes anonymous authority claims without citing any actual source.",
        example_bad="Recent studies have shown that pruning reduces energy consumption.",
        example_good="Structured pruning reduces inference energy by up to 31% \\cite{han2023pruning}.",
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
            if sec.kind == "abstract":
                continue
            for s in sec.sentences:
                if s.has_citation:
                    continue
                for regex in _VAGUE_CLAIM_RES:
                    m = regex.search(s.text)
                    if m:
                        issues.append(
                            Issue(
                                rule_id=self.meta.id,
                                severity=severity,
                                line=s.line,
                                offset=s.start,
                                end_line=s.end_line,
                                section=sec.title,
                                message=f'Vague literature claim without citation: "{m.group(0)}"',
                                suggestion="Add explicit \\cite{...} references and name the specific result.",
                                excerpt=make_excerpt(s.text),
                            )
                        )
                        break
        return issues


class LatexTypographyHygieneRule(BaseRule):
    meta = RuleMeta(
        id="LX004",
        name="latex-typography-hygiene",
        category="latex",
        default_severity=Severity.INFO,
        description="Flags raw straight quotes or leaked Markdown syntax (**bold**) inside LaTeX files.",
        why="LLMs sometimes leak Markdown bolding or straight quotes into .tex files instead of proper LaTeX markup.",
        example_bad='This is a "key" **contribution** in LaTeX.',
        example_good="This is a ``key'' \\textbf{contribution} in LaTeX.",
    )

    def check(
        self,
        doc: Document,
        config: LintConfig,
        severity: Severity,
        code_inventory: CodeInventory | None = None,
    ) -> list[Issue]:
        if doc.doc_format != "latex":
            return []
        issues: list[Issue] = []
        for sentence in doc.sentences:
            common = {
                "rule_id": self.meta.id,
                "line": sentence.line,
                "section": sentence.section,
                "excerpt": make_excerpt(sentence.text),
            }
            for m in _LEAKED_MD_BOLD_RE.finditer(sentence.text):
                start, end = sentence.offsets[m.start()], sentence.offsets[m.end() - 1] + 1
                literal = doc.raw_text[start:end] == m.group(0)
                issues.append(
                    Issue(
                        severity=Severity.ERROR if severity != Severity.INFO else Severity.WARNING,
                        offset=start,
                        match=m.group(0),
                        message="Leaked Markdown bold syntax (**...**) found in LaTeX file.",
                        suggestion="Replace **text** with \\textbf{text}.",
                        fix=Fix(start, end, "\\textbf{" + m.group(0)[2:-2] + "}") if literal else None,
                        **common,
                    )
                )
            # The parser turns ``x'' into "x", so check the source for a literal straight quote.
            straight = [
                off
                for ch, off in zip(sentence.text, sentence.offsets)
                if ch == '"' and doc.raw_text[off] == '"' and not doc.is_code(off)
            ]
            if straight:
                issues.append(
                    Issue(
                        severity=severity,
                        offset=straight[0],
                        message='Straight double quotes ("...") used in LaTeX prose.',
                        suggestion="Use LaTeX typographic quotes: ``quoted text''.",
                        **common,
                    )
                )
        return issues
