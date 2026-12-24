"""Section-aware academic rules: Abstract discipline and Abstract-Conclusion echo."""

from __future__ import annotations

import re

from englisheslint.config import LintConfig
from englisheslint.models import CodeInventory, Document, Issue, RuleMeta, Severity
from englisheslint.rules.base import BaseRule

_STOPWORDS = frozenset(
    {
        "the", "a", "an", "and", "or", "but", "of", "to", "in", "on", "for", "with", "by", "at",
        "from", "as", "is", "are", "was", "were", "be", "been", "being", "that", "this", "these",
        "those", "it", "its", "we", "our", "they", "their", "which", "who", "can", "may", "will",
        "has", "have", "had", "into", "over", "under", "between", "through", "during", "than",
        "also", "such", "more", "most", "using", "used", "paper", "study", "work", "method",
        "results", "show", "shows", "proposed", "approach", "based",
    }
)


def _content_words(text: str) -> set[str]:
    words = re.findall(r"[a-z]{4,}", text.lower())
    return {w for w in words if w not in _STOPWORDS}


class AbstractDisciplineRule(BaseRule):
    meta = RuleMeta(
        id="SC001",
        name="abstract-discipline",
        category="section",
        default_severity=Severity.WARNING,
        description="Checks Abstract length (100-250 words) and prohibits citations inside the Abstract.",
        why="Academic abstracts should stand alone cleanly within venue word limits and without bibliography pointers.",
        example_bad="A 340-word abstract containing \\cite{smith2023}.",
        example_good="A concise 150-200 word abstract covering problem, method, and quantified result.",
    )

    def check(
        self,
        doc: Document,
        config: LintConfig,
        severity: Severity,
        code_inventory: CodeInventory | None = None,
    ) -> list[Issue]:
        issues: list[Issue] = []
        abstract_secs = [s for s in doc.sections if s.kind == "abstract"]
        for sec in abstract_secs:
            wc = sec.word_count
            if wc > config.abstract_max_words:
                issues.append(
                    Issue(
                        rule_id=self.meta.id,
                        severity=severity,
                        line=sec.line,
                        end_line=sec.end_line,
                        section=sec.title,
                        message=f"Abstract is too long ({wc} words; limit <= {config.abstract_max_words}).",
                        suggestion="Tighten to 4-6 sentences: problem, gap, method, key quantitative result.",
                    )
                )
            elif 0 < wc < config.abstract_min_words:
                issues.append(
                    Issue(
                        rule_id=self.meta.id,
                        severity=Severity.INFO,
                        line=sec.line,
                        end_line=sec.end_line,
                        section=sec.title,
                        message=f"Abstract is very short ({wc} words; typical >= {config.abstract_min_words}).",
                        suggestion="Ensure the abstract states context, method, and at least one concrete result.",
                    )
                )

            if not config.allow_abstract_citations:
                for s in sec.sentences:
                    if s.has_citation:
                        issues.append(
                            Issue(
                                rule_id=self.meta.id,
                                severity=severity,
                                line=s.line,
                                offset=s.start,
                                end_line=s.end_line,
                                section=sec.title,
                                message="Citation found inside the Abstract.",
                                suggestion="Remove citations from the Abstract so it remains self-contained (standard IEEE/ACM style).",
                            )
                        )
        return issues


class AbstractConclusionEchoRule(BaseRule):
    meta = RuleMeta(
        id="SC002",
        name="abstract-conclusion-echo",
        category="section",
        default_severity=Severity.WARNING,
        description="Flags conclusions that heavily echo or paraphrase the Abstract.",
        why="LLMs often copy-paste the abstract into the conclusion instead of discussing implications, limitations, and concrete next steps.",
        example_bad="Conclusion reusing >55% of the exact content vocabulary from the Abstract.",
        example_good="Conclusion synthesizing key takeaways, limitations, and specific follow-up experiments.",
    )

    def check(
        self,
        doc: Document,
        config: LintConfig,
        severity: Severity,
        code_inventory: CodeInventory | None = None,
    ) -> list[Issue]:
        abstracts = [s for s in doc.sections if s.kind == "abstract" and s.word_count >= 25]
        conclusions = [s for s in doc.sections if s.kind == "conclusion" and s.word_count >= 25]
        if not abstracts or not conclusions:
            return []

        abs_words = _content_words(" ".join(p.text for p in abstracts[0].paragraphs))
        conc_sec = conclusions[-1]
        conc_words = _content_words(" ".join(p.text for p in conc_sec.paragraphs))
        if len(abs_words) < 8 or len(conc_words) < 8:
            return []

        overlap = len(abs_words & conc_words) / min(len(abs_words), len(conc_words))
        if overlap > config.max_abstract_conclusion_overlap:
            pct = int(round(overlap * 100))
            return [
                Issue(
                    rule_id=self.meta.id,
                    severity=severity,
                    line=conc_sec.line,
                    end_line=conc_sec.end_line,
                    section=conc_sec.title,
                    message=f"Conclusion strongly echoes the Abstract ({pct}% content-word overlap).",
                    suggestion="Focus the Conclusion on implications, limitations, and concrete future work instead of repeating the Abstract.",
                )
            ]
        return []
