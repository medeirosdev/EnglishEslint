#!/usr/bin/env python3
"""Measure the rules on open-access journal articles from Europe PMC, mostly biomedical and social science.

    python benchmarks/pmc.py select      # draw the articles again (IDs are already in pmc_corpus.json)
    python benchmarks/pmc.py download    # a few minutes
    python benchmarks/pmc.py measure     # under a minute

The XML is converted to Markdown, so this benchmark also exercises the Markdown parser. Only IDs are
stored in the repository. The articles belong to their authors and stay in the cache.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from false_positives import lint_paper, percentile_table, report_table  # noqa: E402

API = "https://www.ebi.ac.uk/europepmc/webservices/rest"
CORPUS = HERE / "pmc_corpus.json"
TOPICS = (
    "medicine", "biology", "psychology", "education", "economics", "sociology", "ecology", "engineering",
    "nursing", "agriculture", "chemistry", "linguistics", "computer science", "public health", "history",
)  # fmt: skip
YEARS = range(2010, 2022)
_DROP = {"table-wrap", "fig", "disp-formula", "ref-list", "supplementary-material", "fn-group", "boxed-text"}


def _get(url: str) -> bytes:
    for attempt in range(5):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "english-lint-benchmark/1.0"})
            with urllib.request.urlopen(request, timeout=60) as response:
                return response.read()
        except OSError:
            time.sleep(3 * (attempt + 1))
    return b""


def select() -> None:
    """Take one random open-access research article per topic and year."""

    def one(job: tuple[str, int]) -> dict | None:
        topic, year = job
        query = (
            f'KW:"{topic}" AND OPEN_ACCESS:y AND HAS_FT:y AND LANG:eng AND PUB_TYPE:"research-article" '
            f"AND FIRST_PDATE:[{year}-01-01 TO {year}-12-31]"
        )
        parameters = {"query": query, "format": "json", "pageSize": 50, "resultType": "lite"}
        data = json.loads(_get(f"{API}/search?{urllib.parse.urlencode(parameters)}") or "{}")
        found = [r["pmcid"] for r in data.get("resultList", {}).get("result", []) if r.get("pmcid")]
        if not found:
            return None
        pmcid = random.Random(f"{topic}{year}").choice(found)
        half = "tune" if int(hashlib.sha256(pmcid.encode()).hexdigest(), 16) % 2 else "test"
        return {"id": pmcid, "topic": topic, "year": year, "split": half}

    with ThreadPoolExecutor(3) as pool:
        rows = [r for r in pool.map(one, [(t, y) for t in TOPICS for y in YEARS]) if r]
    papers = list({r["id"]: r for r in rows}.values())
    CORPUS.write_text(json.dumps({"papers": papers}, indent=1) + "\n", encoding="utf-8")
    print(len(papers), "articles")


def _inline(node: ET.Element) -> str:
    parts = [node.text or ""]
    for child in node:
        if child.tag in ("xref", "sup") and re.fullmatch(r"[\s\d,;–\-\[\]()]*", "".join(child.itertext())):
            pass  # numbered citation
        elif child.tag in ("inline-formula", "tex-math"):
            parts.append("X")
        elif child.tag not in _DROP and child.tag != "list":
            parts.append(_inline(child))
        parts.append(child.tail or "")
    return "".join(parts)


def _clean(node: ET.Element) -> str:
    text = " ".join(_inline(node).split())
    text = re.sub(r"\s*[\[(](?:[\s,;–-]|and)*[\])]", "", text)  # brackets left empty by removed citations
    return re.sub(r"\s+([.,;:])", r"\1", text)


def to_markdown(xml: bytes) -> str:
    root = ET.fromstring(xml)
    title = root.find(".//article-title")
    out = [f"# {_clean(title)}" if title is not None else "# Untitled"]
    abstract = next((a for a in root.iter("abstract") if not a.get("abstract-type")), None)
    if abstract is not None:
        out += ["## Abstract", *(_clean(p) for p in abstract.iter("p"))]

    def walk(node: ET.Element, level: int) -> None:
        for child in node:
            if child.tag == "sec":
                heading = child.find("title")
                if heading is not None:
                    out.append("#" * min(level, 6) + " " + _clean(heading))
                walk(child, level + 1)
            elif child.tag == "p":
                out.append(_clean(child))
                for items in child.iter("list"):
                    out.append("\n".join(f"- {_clean(p)}" for p in items.iter("p")))
            elif child.tag == "list":
                out.append("\n".join(f"- {_clean(p)}" for p in child.iter("p")))

    body = root.find(".//body")
    if body is not None:
        walk(body, 2)
    return "\n\n".join(block for block in out if block.strip()) + "\n"


def download(cache: Path) -> None:
    cache.mkdir(parents=True, exist_ok=True)

    def one(paper: dict) -> None:
        target = cache / f"{paper['id']}.md"
        if target.exists():
            return
        xml = _get(f"{API}/{paper['id']}/fullTextXML")
        try:
            target.write_text(to_markdown(xml), encoding="utf-8")
        except ET.ParseError as exc:
            print(paper["id"], exc, flush=True)

    with ThreadPoolExecutor(3) as pool:
        list(pool.map(one, json.loads(CORPUS.read_text(encoding="utf-8"))["papers"]))
    print(len(list(cache.glob("*.md"))), "articles in the cache")


def _lint(job: tuple[str, str, str]) -> tuple[str, dict] | None:
    result = lint_paper(Path(job[1]), job[2]) if Path(job[1]).exists() else None
    return (job[0], result) if result else None


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("select", "download", "measure", "percentiles"))
    parser.add_argument("--cache", type=Path, default=HERE / ".cache" / "pmc")
    parser.add_argument("--split", choices=("tune", "test", "all"), default="test")
    parser.add_argument("--profile", default="academic-journal")
    parser.add_argument("--examples", metavar="RULE", help="List what a rule matched instead of the table.")
    args = parser.parse_args()
    if args.command == "select":
        select()
    elif args.command == "download":
        download(args.cache)
    else:
        papers = json.loads(CORPUS.read_text(encoding="utf-8"))["papers"]
        jobs = [
            (p["id"], str(args.cache / f"{p['id']}.md"), args.profile)
            for p in papers
            if args.split in ("all", p["split"])
        ]
        if args.command == "percentiles":
            return percentile_table([Path(path) for _, path, _ in jobs if Path(path).exists()])
        with ProcessPoolExecutor() as pool:
            results = dict(r for r in pool.map(_lint, jobs) if r)
        report_table(results, len(jobs), args.profile, args.examples)


if __name__ == "__main__":
    main()
