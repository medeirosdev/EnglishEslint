"""Objective LaTeX checks: undefined references, uncited floats, missing bibliography keys, acronyms."""

from __future__ import annotations

import difflib
import re

from englisheslint.config import LintConfig
from englisheslint.lexicons.acronyms import COMMON_ACRONYMS
from englisheslint.models import CodeInventory, Document, Issue, RuleMeta, Severity
from englisheslint.rules.base import BaseRule, make_excerpt


def _closest(key: str, known: list[str]) -> str:
    match = difflib.get_close_matches(key, known, n=1, cutoff=0.75)
    return f" Did you mean '{match[0]}'?" if match else ""


class UndefinedReferenceRule(BaseRule):
    meta = RuleMeta(
        id="LX005",
        name="undefined-reference",
        category="latex",
        default_severity=Severity.ERROR,
        description="Flags \\ref and similar commands whose \\label does not exist.",
        why="An undefined reference is printed as '??' in the compiled paper.",
        example_bad="Figure~\\ref{fig:latency} when only \\label{fig:lat} exists.",
        example_good="Figure~\\ref{fig:lat}",
    )

    def check(
        self,
        doc: Document,
        config: LintConfig,
        severity: Severity,
        code_inventory: CodeInventory | None = None,
    ) -> list[Issue]:
        refs = doc.references
        if refs is None or refs.external:
            return []
        return [
            Issue(
                rule_id=self.meta.id,
                severity=severity,
                line=1,
                offset=offset,
                match=key,
                message=f'Reference to undefined label: "{key}"',
                suggestion="Add the \\label or correct the name." + _closest(key, list(refs.labels)),
            )
            for key, offset in refs.references
            if key not in refs.labels
        ]


class UncitedFloatRule(BaseRule):
    meta = RuleMeta(
        id="LX006",
        name="uncited-float",
        category="latex",
        default_severity=Severity.WARNING,
        description="Flags labelled figures and tables that the text never references.",
        why="Readers need the text to tell them when to look at a figure or table, and most venues require it.",
        example_bad="A figure with \\label{fig:setup} and no \\ref{fig:setup} anywhere.",
        example_good="Figure~\\ref{fig:setup} shows the test setup.",
    )

    def check(
        self,
        doc: Document,
        config: LintConfig,
        severity: Severity,
        code_inventory: CodeInventory | None = None,
    ) -> list[Issue]:
        refs = doc.references
        if refs is None:
            return []
        used = {key for key, _ in refs.references}
        issues: list[Issue] = []
        for item in refs.floats:
            if used.isdisjoint(item.labels):
                kind = "Table" if "table" in item.env else "Figure"
                issues.append(
                    Issue(
                        rule_id=self.meta.id,
                        severity=severity,
                        line=1,
                        offset=item.offset,
                        match=item.labels[0],
                        message=f'{kind} is never referenced in the text: "{item.labels[0]}"',
                        suggestion=f"Mention it with \\ref{{{item.labels[0]}}} where it supports the argument, or remove it.",
                    )
                )
        return issues


class MissingBibEntryRule(BaseRule):
    meta = RuleMeta(
        id="LX007",
        name="missing-bib-entry",
        category="latex",
        default_severity=Severity.ERROR,
        description="Flags \\cite keys that are absent from the bibliography.",
        why="A missing key is printed as '[?]'. In AI-assisted drafts it often points to an invented source.",
        example_bad="\\cite{smith2023fast} when the .bib file has no such entry.",
        example_good="\\cite{smith2023} with a matching @article{smith2023, ...}.",
    )

    def check(
        self,
        doc: Document,
        config: LintConfig,
        severity: Severity,
        code_inventory: CodeInventory | None = None,
    ) -> list[Issue]:
        refs = doc.references
        if refs is None or refs.bibliography is None:
            return []
        known = sorted(refs.bibliography)
        return [
            Issue(
                rule_id=self.meta.id,
                severity=severity,
                line=1,
                offset=offset,
                match=key,
                message=f'Citation key not found in the bibliography: "{key}"',
                suggestion="Add the entry or correct the key." + _closest(key.lower(), known),
            )
            for key, offset in refs.citations
            if key.lower() not in refs.bibliography
        ]


_ACRONYM_RE = re.compile(r"(?<![\w.@/\\-])([A-Z][A-Z0-9]{1,5}(?:-[A-Z0-9]{1,4})?)(?:s|'s|’s)?(?![\w@/])")


class UndefinedAcronymRule(BaseRule):
    meta = RuleMeta(
        id="AC002",
        name="undefined-acronym",
        category="lexical",
        default_severity=Severity.INFO,
        description="Flags acronyms that are used repeatedly but never spelled out.",
        why="Readers from a neighboring field may not know the acronyms of yours.",
        example_bad="We trained the GRNN for ten epochs. (GRNN is never expanded.)",
        example_good="We trained a gated recurrent neural network (GRNN) for ten epochs.",
    )

    MIN_USES = 3

    def check(
        self,
        doc: Document,
        config: LintConfig,
        severity: Severity,
        code_inventory: CodeInventory | None = None,
    ) -> list[Issue]:
        text = " ".join(p.text for p in doc.paragraphs)
        uses: dict[str, list] = {}
        for sentence in doc.sentences:
            letters = [c for c in sentence.text if c.isalpha()]
            if sum(c.isupper() for c in letters) > len(letters) / 2:
                continue  # a heading or a line written in capitals
            for m in _ACRONYM_RE.finditer(sentence.text):
                name = m.group(1)
                if sum(c.isalpha() for c in name) >= 2 and not doc.is_code(sentence.offsets[m.start()]):
                    uses.setdefault(name, []).append((sentence, m.start(1)))

        issues: list[Issue] = []
        for name, places in uses.items():
            base = name.split("-")[0]
            if (
                len(places) < self.MIN_USES
                or name in COMMON_ACRONYMS
                or base in COMMON_ACRONYMS
                or name.lower() in config.ignore_terms
                or re.fullmatch(r"[IVXLC]+|(?:RQ|H|Q|T|S|P)+\d+", name)  # numerals, research questions, hypotheses
                or _is_defined(name, text, doc)
                or (base != name and _is_defined(base, text, doc))
            ):
                continue
            sentence, start = places[0]
            issues.append(
                Issue(
                    rule_id=self.meta.id,
                    severity=severity,
                    line=sentence.line,
                    offset=sentence.offsets[start],
                    section=sentence.section,
                    match=name,
                    message=f'Acronym used {len(places)} times but never spelled out: "{name}"',
                    suggestion=f"Write the full term followed by ({name}) at first use, or add it to ignore_terms.",
                    excerpt=make_excerpt(sentence.text),
                )
            )
        return issues


def _is_defined(name: str, text: str, doc: Document) -> bool:
    escaped = re.escape(name)
    # "long form (ABC)", "long form (ABCs, ...)", "ABC (long form)", "ABC stands for", "ABC, the ..."
    if re.search(rf"[(\[][^()\[\]]{{0,40}}\b{escaped}s?\b[^()\[\]]{{0,40}}[)\]]", text):
        return True
    if re.search(rf"\b{escaped}s?\s*(?:\((?=[^()]*[a-z]{{3}}[^()]*\s)|(?:stands|short) for\b|denotes\b|refers to\b)", text):
        return True
    # \newacronym{abc}{ABC}{...}, \acrodef{ABC}{...}, \DeclareAcronym{abc}{short=ABC, ...}
    if re.search(rf"\\(?:newacronym|acro|acrodef|newabbreviation|DeclareAcronym|nomenclature)\b[^\n]*\b{escaped}\b", doc.raw_text):
        return True
    # The initials of consecutive words spell the acronym somewhere in the text
    letters = [c for c in name.lower() if c.isalpha()]
    pattern = r"\b" + r"[\s-]+(?:(?:of|the|and|for|in|to|a|on|with)\s+)?".join(rf"{c}[a-z]+" for c in letters)
    return len(letters) >= 3 and bool(re.search(pattern, text, re.IGNORECASE))
