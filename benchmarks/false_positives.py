#!/usr/bin/env python3
"""Measure how often each rule fires on papers written before LLM writing tools existed.

    python benchmarks/false_positives.py download   # about 40 minutes: arXiv asks for 3 s between requests
    python benchmarks/false_positives.py measure    # seconds

Only arXiv IDs are stored in the repository. The papers belong to their authors and stay in the cache.
"""

from __future__ import annotations

import argparse
import gzip
import io
import json
import statistics
import sys
import tarfile
import time
import urllib.request
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path, PurePosixPath

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))

from englisheslint.config import get_profile  # noqa: E402
from englisheslint.engine import lint_file  # noqa: E402
from englisheslint.parsers.common import flesch_kincaid_grade, sentence_length_stats  # noqa: E402
from englisheslint.rules import ALL_RULES  # noqa: E402

CORPUS = HERE / "human_corpus.json"
MAX_BYTES = 60_000_000
_KEEP = {".tex", ".bib", ".bbl"}


_MEASURES = (
    "Words per sentence",
    "Commas per sentence",
    "Words per paragraph",
    "Sentences per paragraph",
    "Flesch-Kincaid grade per section",
    "Sentence length deviation per section",
)


def _save_sources(data: bytes, target: Path) -> int:
    """Store only the text sources of an arXiv package. Nothing from it is executed."""
    if data[:2] == b"\x1f\x8b":
        data = gzip.GzipFile(fileobj=io.BytesIO(data)).read(MAX_BYTES * 4)
    texts: dict[str, bytes] = {}
    try:
        with tarfile.open(fileobj=io.BytesIO(data)) as archive:
            for member in archive:
                name = PurePosixPath(member.name)
                if member.isfile() and name.suffix.lower() in _KEEP and member.size < 5_000_000:
                    if not name.is_absolute() and ".." not in name.parts:
                        texts[str(name)] = archive.extractfile(member).read()
    except tarfile.TarError:
        if b"\\begin{document}" in data:  # single-file submission
            texts["main.tex"] = data
    for name, content in texts.items():
        path = target / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    return len(texts)


def download(cache: Path) -> None:
    papers = json.loads(CORPUS.read_text(encoding="utf-8"))["papers"]
    for paper in papers:
        target = cache / paper["id"]
        if (target / ".done").exists():
            continue
        target.mkdir(parents=True, exist_ok=True)
        request = urllib.request.Request(
            f"https://export.arxiv.org/e-print/{paper['id']}", headers={"User-Agent": "english-lint-benchmark/1.0"}
        )
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                count = _save_sources(response.read(MAX_BYTES), target)
            (target / ".done").write_text(str(count))
            print(f"{paper['id']}: {count} source file(s)", flush=True)
        except (OSError, EOFError) as exc:
            print(f"{paper['id']}: {exc}", flush=True)
        time.sleep(3)


def _main_file(directory: Path) -> Path | None:
    candidates = [p for p in directory.rglob("*.tex") if b"\\begin{document}" in p.read_bytes()]
    return max(candidates, key=lambda p: p.stat().st_size, default=None)


def paper_values(path: Path) -> dict[str, list[float]] | None:
    report = lint_file(path)
    if report.word_count < 1000:
        return None
    values: dict[str, list[float]] = {name: [] for name in _MEASURES}
    for section in report.document.sections:
        prose = [s for s in section.sentences if s.kind == "prose"]
        values["Words per sentence"].extend(s.word_count for s in prose)
        values["Commas per sentence"].extend(s.text.count(",") for s in prose)
        if len(prose) >= 3 and sum(s.word_count for s in prose) >= 35:
            values["Flesch-Kincaid grade per section"].append(flesch_kincaid_grade(prose))
        if len(prose) >= 5:
            values["Sentence length deviation per section"].append(sentence_length_stats(prose)[1])
        if section.kind != "abstract":
            paragraphs = [p for p in section.paragraphs if p.kind == "prose"]
            values["Words per paragraph"].extend(p.word_count for p in paragraphs)
            values["Sentences per paragraph"].extend(len(p.sentences) for p in paragraphs)
    return {k: sorted(v) for k, v in values.items()}


def percentile_table(paths: list[Path]) -> None:
    """Print the median across papers of each paper's own percentiles, so that long papers do not dominate."""
    with ProcessPoolExecutor() as pool:
        results = [r for r in pool.map(paper_values, paths) if r]
    points = (10, 50, 90, 95, 98)
    print("| Measure | " + " | ".join(f"p{p}" for p in points) + " |\n| --- |" + " ---: |" * len(points))
    for name in _MEASURES:
        cells = []
        for p in points:
            each = [r[name][min(len(r[name]) - 1, len(r[name]) * p // 100)] for r in results if r[name]]
            cells.append(f"{statistics.median(each):.3g}")
        print(f"| {name} | " + " | ".join(cells) + " |")


def lint_paper(path: Path, profile: str = "academic-clear") -> dict | None:
    """Lint one full paper and summarize the report, or return None when there is too little prose."""
    report = lint_file(path, config=get_profile(profile))
    if report.word_count < 1000:  # not a full English paper, or a format the parser cannot read
        return None
    return {
        "words": report.word_count,
        "ai": report.ai_score,
        "clarity": report.clarity_score,
        "ai_gate": report.ai_score >= report.ai_threshold
        and not any(i.group == "ai" and i.severity.value == "error" for i in report.issues),
        "passed": report.passed,
        "strict": lint_file(path, config=get_profile("academic-strict")).passed,
        "rules": dict(Counter(i.rule_id for i in report.issues)),
        "matches": [(i.rule_id, i.match.lower() or i.message, i.excerpt) for i in report.issues],
    }


def _lint(job: tuple[str, str, str]) -> tuple[str, dict] | None:
    main = _main_file(Path(job[1]))
    result = lint_paper(main, job[2]) if main else None
    return (job[0], result) if result else None


def measure(cache: Path, split: str, corpus_set: str, profile: str, examples: str | None) -> None:
    papers = json.loads(CORPUS.read_text(encoding="utf-8"))["papers"]
    jobs = [
        (p["id"], str(cache / p["id"]), profile)
        for p in papers
        if split in ("all", p["split"]) and corpus_set in ("all", p["set"])
    ]
    with ProcessPoolExecutor() as pool:
        results = dict(r for r in pool.map(_lint, jobs) if r)
    report_table(results, len(jobs), profile, examples)


def report_table(results: dict[str, dict], requested: int, profile: str, examples: str | None) -> None:
    if not results:
        sys.exit("No papers in the cache. Run the download step first.")

    if examples:
        phrases = Counter((m[1]) for r in results.values() for m in r["matches"] if m[0] == examples)
        for phrase, count in phrases.most_common(40):
            sample = next(m[2] for r in results.values() for m in r["matches"] if m[:2] == (examples, phrase))
            print(f"{count:5d}  {phrase}  |  {sample}")
        return

    total = len(results)
    words = sum(r["words"] for r in results.values())
    ai, clarity = (sorted(r[k] for r in results.values()) for k in ("ai", "clarity"))
    print(f"Papers: {total} of {requested}, {words:,} words\n")
    print(f"- Median scores: AI patterns {ai[total // 2]}, clarity {clarity[total // 2]}")
    print(f"- Pass the AI-pattern gate: {sum(r['ai_gate'] for r in results.values())} of {total}")
    print(f"- Reach the clarity minimum: {sum(c >= 80 for c in clarity)} of {total}")
    print(f"- Pass everything with {profile}: {sum(r['passed'] for r in results.values())} of {total}")
    print(f"- Pass everything with academic-strict: {sum(r['strict'] for r in results.values())} of {total}\n")
    print("| Rule | Name | Score | Papers flagged | Issues per 1,000 words |")
    print("| --- | --- | --- | ---: | ---: |")
    rows = []
    for rule in ALL_RULES:
        flagged = sum(1 for r in results.values() if rule.meta.id in r["rules"])
        count = sum(r["rules"].get(rule.meta.id, 0) for r in results.values())
        rows.append((flagged, count, rule.meta))
    for flagged, count, meta in sorted(rows, key=lambda r: (-r[0], -r[1], r[2].id)):
        if meta.id in ("CB001", "CG001"):
            continue  # need project configuration or source code
        rate = f"{100 * flagged / total:.0f}%"
        group = "AI" if meta.ai_pattern else "clarity"
        print(f"| `{meta.id}` | {meta.name} | {group} | {rate} | {1000 * count / words:.2f} |")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("download", "measure", "percentiles"))
    parser.add_argument("--cache", type=Path, default=HERE / ".cache")
    parser.add_argument("--split", choices=("tune", "test", "all"), default="test")
    parser.add_argument("--set", choices=("2018", "2008-2021", "all"), default="all", help="Which sample to use.")
    parser.add_argument("--profile", default="academic-clear")
    parser.add_argument("--examples", metavar="RULE", help="List what a rule matched instead of the table.")
    args = parser.parse_args()
    if args.command == "download":
        download(args.cache)
    elif args.command == "percentiles":
        papers = json.loads(CORPUS.read_text(encoding="utf-8"))["papers"]
        chosen = [p for p in papers if args.split in ("all", p["split"]) and args.set in ("all", p["set"])]
        percentile_table([main for p in chosen if (main := _main_file(args.cache / p["id"]))])
    else:
        measure(args.cache, args.split, args.set, args.profile, args.examples)


if __name__ == "__main__":
    main()
