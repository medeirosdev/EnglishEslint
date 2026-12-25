#!/usr/bin/env python3
"""Check that the linter keeps its promises on every text of the other benchmarks.

    python benchmarks/robustness.py            # about a minute, needs the caches of the other scripts

For each document: no crash, scores between 0 and 100, the same result twice, every reported position holds
the reported text, and automatic fixes neither add issues nor find anything left to do in a second pass.
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "src")]

from englisheslint.engine import lint_text  # noqa: E402
from englisheslint.fixes import _apply  # noqa: E402


def check(job: tuple[str, str, str]) -> list[str]:
    name, doc_format, text = job
    problems = []
    try:
        report = lint_text(text, path=name, doc_format=doc_format)
        again = lint_text(text, path=name, doc_format=doc_format)
        key = [(i.rule_id, i.line, i.column, i.message) for i in report.issues]
        if key != [(i.rule_id, i.line, i.column, i.message) for i in again.issues]:
            problems.append("not deterministic")
        if not (0 <= report.ai_score <= 100 and 0 <= report.clarity_score <= 100):
            problems.append("score out of range")
        source = report.files[0].text if report.files else text
        lines = source.count("\n") + 1
        for issue in report.issues:
            if not 1 <= issue.line <= lines:
                problems.append(f"{issue.rule_id}: line {issue.line} of {lines}")
            if issue.offset is not None and issue.match and not issue.rule_id.startswith("LX"):  # LX points at the command
                first = issue.match.split()[0]
                if source[issue.offset : issue.offset + len(first)] != first:
                    found = source[issue.offset : issue.offset + 20]
                    problems.append(f"{issue.rule_id}: {issue.match!r} points at {found!r}")
        fixes = {(i.fix.start, i.fix.end): i.fix for i in report.issues if i.fix}
        if fixes:
            fixed = lint_text(_apply(source, list(fixes.values()))[0], path=name, doc_format=doc_format)
            if any(i.fix for i in fixed.issues):
                problems.append(f"fixes left after a fix: {[i.match for i in fixed.issues if i.fix][:3]}")
            before, after = (Counter(i.rule_id for i in r.issues if i.match) for r in (report, fixed))
            before["AI007"] = after["AI007"]  # deleting an opener can put another stock phrase first in the sentence
            if added := after - before:
                problems.append(f"a fix added {dict(added)}")
    except Exception as exc:  # noqa: BLE001 - any crash is a finding
        problems.append(f"{type(exc).__name__}: {exc}")
    return [f"{name}: {p}" for p in problems]


def jobs(cache: Path) -> list[tuple[str, str, str]]:
    found = [(str(p), "markdown", p.read_text(encoding="utf-8")) for p in sorted(cache.glob("pmc/*.md"))]
    for path in sorted(cache.glob("[0-9]*/**/*.tex")):
        found.append((str(path.relative_to(cache)), "latex", path.read_bytes().decode("utf-8", "replace")))
    for path in sorted((*cache.glob("hape2/*.json"), *cache.glob("raid/*.json"))):
        rows = json.loads(path.read_text(encoding="utf-8"))
        found += [(f"{path.stem} {r['title'][:40]}", "text", r["text"]) for r in rows[:100]]
    return found


def main() -> None:
    documents = jobs(HERE / ".cache")
    with ProcessPoolExecutor() as pool:
        problems = [p for result in pool.map(check, documents, chunksize=8) for p in result]
    print(f"{len(documents):,} documents, {sum(len(d[2].split()) for d in documents):,} words, {len(problems)} problems")
    print("\n".join(problems[:60]))
    sys.exit(bool(problems))


if __name__ == "__main__":
    main()
