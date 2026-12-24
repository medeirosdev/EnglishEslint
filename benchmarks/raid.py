#!/usr/bin/env python3
"""Compare the rules on human and AI-written abstracts from the RAID dataset (Dugan et al., 2024, MIT license).

    python benchmarks/raid.py download     # a few minutes
    python benchmarks/raid.py detect       # how much AI and human text each rule flags
    python benchmarks/raid.py local        # the same for the texts of generate_local.py
    python benchmarks/raid.py phrases      # which lexicon entries separate AI from human text
    python benchmarks/raid.py mine         # phrases that AI overuses and the lexicon lacks

Abstracts are paired: every model wrote an abstract for the title of a human one. Titles are divided
into a tune and a test half by hash, so a title never appears in both.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
import time
import urllib.parse
import urllib.request
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))


from englisheslint.config import get_profile  # noqa: E402
from englisheslint.engine import lint_text  # noqa: E402
from englisheslint.lexicons import academic_data as lex  # noqa: E402

API = "https://datasets-server.huggingface.co/filter"
# GPT-2, GPT-3, MPT and base Mistral are left out: they continue text and do not follow writing instructions.
CHAT_MODELS = ("chatgpt", "gpt4", "llama-chat", "mistral-chat", "mpt-chat", "cohere-chat")
PER_MODEL = 600
PAGE = 100


def split_of(title: str) -> str:
    return "tune" if int(hashlib.sha256(title.encode()).hexdigest(), 16) % 2 else "test"


def _fetch(model: str, offset: int) -> list[dict]:
    where = f"\"domain\"='abstracts' AND \"attack\"='none' AND \"model\"='{model}'"
    if model != "human":
        where += " AND \"decoding\"='sampling' AND \"repetition_penalty\"='no'"
    query = urllib.parse.urlencode(
        {
            "dataset": "liamdugan/raid", "config": "raid", "split": "train",
            "where": where, "offset": offset, "length": PAGE,
        }
    )  # fmt: skip
    for attempt in range(8):
        try:
            request = urllib.request.Request(f"{API}?{query}", headers={"User-Agent": "english-lint-benchmark/1.0"})
            with urllib.request.urlopen(request, timeout=60) as response:
                return [r["row"] for r in json.load(response)["rows"]]
        except (OSError, KeyError, ValueError):  # the server builds its index on first use
            time.sleep(5 * (attempt + 1))
    print(f"{model} {offset}: failed", flush=True)
    return []


def download(cache: Path) -> None:
    cache.mkdir(parents=True, exist_ok=True)

    def one(model: str) -> None:
        path = cache / f"{model}.json"
        if path.exists():
            return
        rows = [row for offset in range(0, PER_MODEL, PAGE) for row in _fetch(model, offset)]
        if len(rows) == PER_MODEL:
            keep = [{"title": r["title"], "text": r["generation"]} for r in rows]
            path.write_text(json.dumps(keep), encoding="utf-8")
        print(f"{model}: {len(rows)} abstracts", flush=True)

    with ThreadPoolExecutor(2) as pool:
        list(pool.map(one, ("human", *CHAT_MODELS)))



def load(cache: Path, split: str) -> dict[str, list[dict]]:
    data = {}
    for model in ("human", *CHAT_MODELS):
        rows = json.loads((cache / f"{model}.json").read_text(encoding="utf-8"))
        data[model] = [r for r in rows if split_of(r["title"]) == split and len(r["text"].split()) >= 40]
    return data


def _lint(text: str, doc_format: str = "text") -> tuple[bool, bool, set[str]]:
    report = lint_text(text, doc_format=doc_format, config=get_profile("academic-clear"))
    ai = [i for i in report.issues if i.group == "ai"]
    rules = {i.rule_id for i in report.issues}
    fails = report.ai_score < report.ai_threshold or any(i.severity.value == "error" for i in ai)
    return bool(ai), fails, rules


def detect(cache: Path, split: str) -> None:
    data = load(cache, split)
    rates: dict[str, dict[str, float]] = {}
    print("| Author | Abstracts | At least one AI pattern | Fails the AI-pattern gate |")
    print("| --- | ---: | ---: | ---: |")
    with ProcessPoolExecutor() as pool:
        for model, rows in data.items():
            results = list(pool.map(_lint, [r["text"] for r in rows], chunksize=20))
            n = len(results)
            low = sum(fails for _, fails, _ in results)
            print(f"| {model} | {n} | {sum(r[0] for r in results) / n:.0%} | {low / n:.0%} |")
            counts = Counter(rule for r in results for rule in r[2])
            rates[model] = {rule: c / n for rule, c in counts.items()}
    print("\n| Rule | Human | AI (mean of models) | Ratio |\n| --- | ---: | ---: | ---: |")
    rows_out = []
    for rule in sorted({r for m in rates.values() for r in m}):
        human = rates["human"].get(rule, 0)
        ai = sum(rates[m].get(rule, 0) for m in CHAT_MODELS) / len(CHAT_MODELS)
        rows_out.append((ai / max(human, 0.001), rule, human, ai))
    for ratio, rule, human, ai in sorted(rows_out, reverse=True):
        print(f"| `{rule}` | {human:.1%} | {ai:.1%} | {ratio:.1f} |")


def _document_frequency(texts: list[str], patterns: dict[str, re.Pattern]) -> Counter:
    return Counter(name for t in texts for name, p in patterns.items() if p.search(t))


def _normalize(text: str) -> str:
    return " ".join(text.lower().replace("’", "'").split())


def _log_odds(ai: int, n_ai: int, human: int, n_human: int) -> tuple[float, float]:
    """Smoothed log-odds ratio and its z-score."""
    a, b, c, d = ai + 0.5, n_ai - ai + 0.5, human + 0.5, n_human - human + 0.5
    value = math.log(a * d / (b * c))
    return value, value / math.sqrt(1 / a + 1 / b + 1 / c + 1 / d)


def local(path: Path) -> None:
    """Test the rules on the sections written by generate_local.py, which no rule was adjusted on."""
    texts = json.loads(path.read_text(encoding="utf-8"))
    print("| Model | Request | Texts | At least one AI pattern | Fails the AI-pattern gate |")
    print("| --- | --- | ---: | ---: | ---: |")
    counts: Counter = Counter()
    for model, prompt in sorted({(t["model"], t["prompt"]) for t in texts}):
        rows = [t["text"] for t in texts if (t["model"], t["prompt"]) == (model, prompt)]
        results = [_lint(re.sub(r"^```\w*$", "", t, flags=re.MULTILINE), "latex") for t in rows]
        counts.update(rule for r in results for rule in r[2])
        flagged, failed = (sum(r[i] for r in results) / len(rows) for i in (0, 1))
        name = "plain" if prompt == "plain" else "sound human"
        print(f"| {model} | {name} | {len(rows)} | {flagged:.0%} | {failed:.0%} |")
    print("\nTexts flagged per rule:", ", ".join(f"{r} {c / len(texts):.0%}" for r, c in counts.most_common(12)))


def phrases(cache: Path, split: str) -> None:
    data = load(cache, split)
    human = [_normalize(r["text"]) for r in data["human"]]
    ai = [_normalize(r["text"]) for m in CHAT_MODELS for r in data[m]]
    groups = {
        "AI001": lex.AI_CLICHES, "AI003": lex.WEAK_HEDGES, "AI004": lex.ZOMBIE_NOUNS,
        "AI005": lex.INFLATED_WORDS, "AI006": lex.EMPTY_INTENSIFIERS,
    }  # fmt: skip
    print("rule\tphrase\tAI per 1000\thuman per 1000\tlog-odds\tz")
    for rule, words in groups.items():
        patterns = {w: re.compile(rf"(?<!\w){re.escape(w)}(?!\w)") for w in words}
        in_ai, in_human = _document_frequency(ai, patterns), _document_frequency(human, patterns)
        rows = []
        for w in words:
            if in_ai[w] + in_human[w]:
                value, z = _log_odds(in_ai[w], len(ai), in_human[w], len(human))
                rows.append((z, w, 1000 * in_ai[w] / len(ai), 1000 * in_human[w] / len(human), value))
        for z, w, a, h, value in sorted(rows, reverse=True):
            print(f"{rule}\t{w}\t{a:.1f}\t{h:.1f}\t{value:+.2f}\t{z:+.1f}")


def mine(cache: Path, split: str, limit: int) -> None:
    """List n-grams that several models overuse, compared with human abstracts of the same titles."""
    data = load(cache, split)
    known = {w for d in (lex.AI_CLICHES, lex.WEAK_HEDGES, lex.INFLATED_WORDS, lex.EMPTY_INTENSIFIERS) for w in d}

    def grams(rows: list[dict]) -> Counter:
        counts: Counter = Counter()
        for r in rows:
            words = re.findall(r"[a-z][a-z'-]*|[.,;:]", _normalize(r["text"]))
            title = set(re.findall(r"[a-z]+", r["title"].lower()))
            seen = set()
            for n in (1, 2, 3, 4):
                for i in range(len(words) - n + 1):
                    gram = words[i : i + n]
                    if not any(w in ".,;:" or w in title and len(w) > 3 for w in gram):
                        seen.add(" ".join(gram))
            counts.update(seen)
        return counts

    human = grams(data["human"])
    per_model = {m: grams(data[m]) for m in CHAT_MODELS}
    n_human, n_ai = len(data["human"]), sum(len(data[m]) for m in CHAT_MODELS)
    total: Counter = sum(per_model.values(), Counter())
    rows = []
    for gram, count in total.items():
        models = sum(per_model[m][gram] / len(data[m]) > 2 * (human[gram] + 0.5) / n_human for m in CHAT_MODELS)
        value, z = _log_odds(count, n_ai, human[gram], n_human)
        if count >= 12 and models >= 3 and value > 1.1 and gram not in known:
            rows.append((z, gram, 1000 * count / n_ai, 1000 * human[gram] / n_human, models))
    print("phrase\tAI per 1000\thuman per 1000\tmodels\tz")
    for z, gram, a, h, models in sorted(rows, reverse=True)[:limit]:
        print(f"{gram}\t{a:.0f}\t{h:.0f}\t{models}\t{z:.1f}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("download", "detect", "local", "phrases", "mine"))
    parser.add_argument("--cache", type=Path, default=HERE / ".cache" / "raid")
    parser.add_argument("--split", choices=("tune", "test"), help="Default: test for detect, tune otherwise.")
    parser.add_argument("--limit", type=int, default=150)
    args = parser.parse_args()
    split = args.split or ("test" if args.command == "detect" else "tune")
    if args.command == "download":
        download(args.cache)
    elif args.command == "detect":
        detect(args.cache, split)
    elif args.command == "local":
        local(HERE / "local_generations.json")
    elif args.command == "phrases":
        phrases(args.cache, split)
    else:
        mine(args.cache, split, args.limit)


if __name__ == "__main__":
    main()
