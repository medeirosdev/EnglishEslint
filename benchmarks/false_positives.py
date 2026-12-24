#!/usr/bin/env python3
"""Measure how often each rule fires on papers written before LLM writing tools existed.

    python benchmarks/false_positives.py download   # about 10 minutes: arXiv asks for 3 s between requests
    python benchmarks/false_positives.py measure    # seconds

Only arXiv IDs are stored in the repository. The papers belong to their authors and stay in the cache.
"""

from __future__ import annotations

import argparse
import gzip
import io
import json
import sys
import tarfile
import time
import urllib.request
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path, PurePosixPath

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))

from englisheslint.engine import lint_file  # noqa: E402
from englisheslint.rules import ALL_RULES  # noqa: E402

CORPUS = HERE / "human_corpus.json"
MAX_BYTES = 60_000_000


def _save_sources(data: bytes, target: Path) -> int:
    """Store only the .tex files of an arXiv source package. Nothing from it is executed."""
    if data[:2] == b"\x1f\x8b":
        data = gzip.GzipFile(fileobj=io.BytesIO(data)).read(MAX_BYTES * 4)
    texts: dict[str, bytes] = {}
    try:
        with tarfile.open(fileobj=io.BytesIO(data)) as archive:
            for member in archive:
                name = PurePosixPath(member.name)
                if member.isfile() and name.suffix.lower() == ".tex" and member.size < 5_000_000:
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
            print(f"{paper['id']}: {count} .tex file(s)", flush=True)
        except (OSError, EOFError) as exc:
            print(f"{paper['id']}: {exc}", flush=True)
        time.sleep(3)


def _main_file(directory: Path) -> Path | None:
    candidates = [p for p in directory.rglob("*.tex") if b"\\begin{document}" in p.read_bytes()]
    return max(candidates, key=lambda p: p.stat().st_size, default=None)


def _lint(job: tuple[str, str]) -> tuple[str, dict] | None:
    paper_id, directory = job
    main = _main_file(Path(directory))
    if main is None:
        return None
    report = lint_file(main)
    if report.word_count < 1000:  # not a full English paper, or a format the parser cannot read
        return None
    return paper_id, {
        "words": report.word_count,
        "score": report.score,
        "passed": report.passed,
        "rules": dict(Counter(i.rule_id for i in report.issues)),
        "matches": [(i.rule_id, i.match.lower() or i.message, i.excerpt) for i in report.issues],
    }


def measure(cache: Path, split: str, examples: str | None) -> None:
    papers = json.loads(CORPUS.read_text(encoding="utf-8"))["papers"]
    jobs = [(p["id"], str(cache / p["id"])) for p in papers if split in ("all", p["split"])]
    with ProcessPoolExecutor() as pool:
        results = dict(r for r in pool.map(_lint, jobs) if r)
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
    scores = sorted(r["score"] for r in results.values())
    passed = sum(r["passed"] for r in results.values())
    print(f"Papers: {total} of {len(jobs)} | Words: {words:,} | Median score: {scores[total // 2]} | Pass: {passed}\n")
    print("| Rule | Name | Severity | Papers flagged | Issues per 1,000 words |")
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
        print(f"| `{meta.id}` | {meta.name} | {meta.default_severity.value} | {rate} | {1000 * count / words:.2f} |")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("download", "measure"))
    parser.add_argument("--cache", type=Path, default=HERE / ".cache")
    parser.add_argument("--split", choices=("tune", "test", "all"), default="test")
    parser.add_argument("--examples", metavar="RULE", help="List what a rule matched instead of the table.")
    args = parser.parse_args()
    if args.command == "download":
        download(args.cache)
    else:
        measure(args.cache, args.split, args.examples)


if __name__ == "__main__":
    main()
