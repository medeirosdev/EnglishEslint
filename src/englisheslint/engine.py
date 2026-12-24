"""Core linting engine: parses documents, runs enabled rules, computes scores and metrics."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from englisheslint.config import LintConfig, get_profile
from englisheslint.models import CodeInventory, Document, Fix, Issue, LintReport, SectionStats, Severity
from englisheslint.parsers import extract_code_inventory, parse_document, parse_file
from englisheslint.parsers.common import flesch_kincaid_grade, sentence_length_stats
from englisheslint.rules import ALL_RULES
from englisheslint.rules.code_grounding import symbols_in_prose
from englisheslint.source import LineIndex, read_source
from englisheslint.suppress import find_suppressions, is_suppressed

# Shorter texts are graded as if they had this many words, so that one issue cannot sink a paragraph
_MIN_WORDS = 450


def compute_score(issues: list[Issue], word_count: int) -> int:
    """Turn the penalty per 450 words into a 0-100 score. The length of a paper does not change it."""
    if word_count == 0:
        return 0  # nothing was checked, so there is nothing to approve
    penalty = sum(issue.severity.penalty for issue in issues)
    return round(max(0.0, 100.0 - penalty / max(1.0, word_count / _MIN_WORDS)))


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
        for issue in found:
            issue.group = "ai" if rule.meta.ai_pattern else "clarity"
        issues.extend(found)

    # Lexical rules know the exact character, which may be on a later line than the sentence start
    lines = LineIndex(doc.raw_text)
    for issue in issues:
        if issue.offset is not None:
            issue.doc_offset = issue.offset
            issue.line = lines.line_at(issue.offset)
            issue.column = lines.column_at(issue.offset)
            issue.end_line = max(issue.line, issue.end_line or issue.line)

    # Sort deterministically by line, severity priority, then rule ID
    sev_order = {Severity.ERROR: 0, Severity.WARNING: 1, Severity.INFO: 2}
    issues.sort(key=lambda i: (i.line, sev_order[i.severity], i.rule_id, i.column or 0))

    suppressions = find_suppressions(doc, {rule.meta.id for rule in ALL_RULES})
    visible = [i for i in issues if not is_suppressed(i, suppressions)]
    suppressed_count = len(issues) - len(visible)
    issues = visible
    for issue in issues:
        _map_to_file(issue, doc, lines)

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
        matched_syms = len(symbols_in_prose(doc, code_inventory))

    warnings = list(doc.warnings)
    if word_count == 0:
        warnings.append(f"{doc.path}: no prose found, nothing was checked")

    report = LintReport(
        path=doc.path,
        doc_format=doc.doc_format,
        profile=cfg.profile,
        ai_score=0,
        ai_threshold=cfg.min_ai_score,
        clarity_score=0,
        clarity_threshold=cfg.min_clarity_score,
        passed=False,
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
        warnings=warnings,
        suppressed_count=suppressed_count,
        files=doc.files,
        document=doc,
    )
    _grade(report, cfg)
    return report


def _map_to_file(issue: Issue, doc: Document, lines: LineIndex) -> None:
    """Translate positions in the expanded document to the file each issue came from."""
    if not doc.line_map:
        issue.path = doc.path
        return

    def locate(offset: int) -> tuple[int, int]:
        line = lines.line_at(offset)
        file_idx, _, file_offset = doc.line_map[line - 1]
        return file_idx, file_offset + offset - lines.starts[line - 1]

    file_idx, file_line, _ = doc.line_map[issue.line - 1]
    source = doc.files[file_idx]
    if issue.end_line is not None:
        end_idx, end_line, _ = doc.line_map[min(issue.end_line, len(doc.line_map)) - 1]
        issue.end_line = end_line if end_idx == file_idx and end_line >= file_line else file_line
    if issue.offset is not None:
        _, issue.offset = locate(issue.offset)
        issue.column = issue.offset - (source.text.rfind("\n", 0, issue.offset) + 1) + 1
    if issue.fix is not None:
        start_idx, start = locate(issue.fix.start)
        end_idx, end = locate(issue.fix.end - 1)
        issue.fix = Fix(start, end + 1, issue.fix.replacement) if start_idx == end_idx else None
    issue.path = source.path
    issue.line = file_line


def _grade(report: LintReport, cfg: LintConfig) -> None:
    report.ai_score = compute_score([i for i in report.issues if i.group == "ai"], report.word_count)
    report.clarity_score = compute_score([i for i in report.issues if i.group != "ai"], report.word_count)
    report.passed = (
        not report.is_empty
        and report.ai_score >= cfg.min_ai_score
        and report.clarity_score >= cfg.min_clarity_score
        and (not cfg.fail_on_errors or report.error_count == 0)
    )


def filter_report(report: LintReport, keep: Callable[[Issue], bool], config: LintConfig) -> None:
    """Drop issues that ``keep`` rejects, then grade the report on what remains."""
    kept = [issue for issue in report.issues if keep(issue)]
    report.filtered_count += len(report.issues) - len(kept)
    report.issues = kept
    _grade(report, config)


def lint_text(
    text: str,
    path: str = "<string>",
    doc_format: str | None = None,
    config: LintConfig | None = None,
    code_paths: list[Path] | None = None,
    code_inventory: CodeInventory | None = None,
) -> LintReport:
    doc = parse_document(text, path=path, doc_format=doc_format)
    inv = extract_code_inventory(code_paths) if code_paths else code_inventory
    return lint_document(doc, config=config, code_inventory=inv)


def lint_file(
    file_path: str | Path,
    doc_format: str | None = None,
    config: LintConfig | None = None,
    code_paths: list[Path] | None = None,
    code_inventory: CodeInventory | None = None,
    follow_inputs: bool = True,
) -> LintReport:
    """Lint a file. LaTeX \\input files are read in place unless ``follow_inputs`` is False."""
    doc = parse_file(read_source(file_path), doc_format=doc_format, follow_inputs=follow_inputs)
    inv = extract_code_inventory(code_paths) if code_paths else code_inventory
    return lint_document(doc, config=config, code_inventory=inv)
