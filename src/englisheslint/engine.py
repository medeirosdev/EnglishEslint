"""Core linting engine: parses documents, runs enabled rules, computes scores and metrics."""

from __future__ import annotations

import re
from pathlib import Path

from englisheslint.config import LintConfig, get_profile
from englisheslint.models import CodeInventory, Document, Issue, LintReport, SectionStats, Severity
from englisheslint.parsers import extract_code_inventory, parse_document
from englisheslint.parsers.common import flesch_kincaid_grade, sentence_length_stats
from englisheslint.rules import ALL_RULES


def compute_score(issues: list[Issue], word_count: int) -> int:
    """Compute a 0-100 clarity/humanity score normalized gently by document length."""
    if not issues:
        return 100
    raw_penalty = sum(issue.severity.penalty for issue in issues)
    # Normalize gracefully for long papers while keeping short excerpts strict
    scale = max(1.0, word_count / 450.0) ** 0.72
    normalized_penalty = raw_penalty / scale
    score = int(round(max(0.0, min(100.0, 100.0 - normalized_penalty))))
    return score


def lint_document(
    doc: Document,
    config: LintConfig | None = None,
    code_inventory: CodeInventory | None = None,
) -> LintReport:
    cfg = config or get_profile("academic-clear")
    issues: list[Issue] = []

    for rule in ALL_RULES:
        eff_severity = cfg.resolve_severity(rule.meta.id, rule.meta.default_severity)
        if eff_severity is None:
            continue
        found = rule.check(doc, cfg, eff_severity, code_inventory=code_inventory)
        issues.extend(found)

    # Sort deterministically by line, severity priority, then rule ID
    sev_order = {Severity.ERROR: 0, Severity.WARNING: 1, Severity.INFO: 2}
    issues.sort(key=lambda i: (i.line, sev_order[i.severity], i.rule_id))

    all_sents = doc.sentences
    all_paras = doc.paragraphs
    word_count = sum(s.word_count for s in all_sents)
    avg_len, std_len = sentence_length_stats(all_sents)
    fk = flesch_kincaid_grade(all_sents)

    # Section breakdown
    sec_stats: list[SectionStats] = []
    for sec in doc.sections:
        sents = sec.sentences
        if not sents:
            continue
        s_avg, s_std = sentence_length_stats(sents)
        s_fk = flesch_kincaid_grade(sents)
        s_issues = sum(1 for i in issues if i.section == sec.title)
        sec_stats.append(
            SectionStats(
                title=sec.title,
                kind=sec.kind,
                word_count=sec.word_count,
                sentence_count=len(sents),
                avg_sentence_length=s_avg,
                sentence_length_std=s_std,
                fk_grade=s_fk,
                issue_count=s_issues,
            )
        )

    # Count matched code symbols if code_inventory is provided
    matched_syms = 0
    code_files_checked = 0
    if code_inventory and not code_inventory.is_empty:
        code_files_checked = len(code_inventory.files)
        full_text = " ".join(p.text for p in all_paras)
        matched_syms = sum(
            1
            for sym in code_inventory.symbols
            if len(sym) >= 4 and re.search(r"\b" + re.escape(sym) + r"\b", full_text)
        )

    score = compute_score(issues, word_count)
    error_count = sum(1 for i in issues if i.severity is Severity.ERROR)
    passed = score >= cfg.min_score and (not cfg.fail_on_errors or error_count == 0)

    return LintReport(
        path=doc.path,
        doc_format=doc.doc_format,
        profile=cfg.profile,
        score=score,
        threshold=cfg.min_score,
        passed=passed,
        issues=issues,
        word_count=word_count,
        sentence_count=len(all_sents),
        paragraph_count=len(all_paras),
        avg_sentence_length=avg_len,
        sentence_length_std=std_len,
        fk_grade=fk,
        section_stats=sec_stats,
        code_files_checked=code_files_checked,
        code_symbols_matched=matched_syms,
    )


def lint_text(
    text: str,
    path: str = "<string>",
    doc_format: str | None = None,
    config: LintConfig | None = None,
    code_paths: list[Path] | None = None,
) -> LintReport:
    doc = parse_document(text, path=path, doc_format=doc_format)
    inv = extract_code_inventory(code_paths) if code_paths else None
    return lint_document(doc, config=config, code_inventory=inv)


def lint_file(
    file_path: str | Path,
    doc_format: str | None = None,
    config: LintConfig | None = None,
    code_paths: list[Path] | None = None,
) -> LintReport:
    p = Path(file_path)
    text = p.read_text(encoding="utf-8")
    return lint_text(text, path=str(p), doc_format=doc_format, config=config, code_paths=code_paths)
