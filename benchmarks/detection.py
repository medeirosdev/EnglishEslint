#!/usr/bin/env python3
"""Compare the rules on human and AI-written academic text.

    python benchmarks/detection.py download   # a few minutes; HAP-E-2 also needs: pip install pyarrow
    python benchmarks/detection.py detect     # how much AI and human text each rule flags
    python benchmarks/detection.py local      # the same for the texts of generate_local.py
    python benchmarks/detection.py phrases    # which lexicon entries separate AI from human text
    python benchmarks/detection.py mine       # phrases that AI overuses and the lexicon lacks

Choose the texts with --dataset:

    raid       abstracts by humans and 6 models of 2022-2023, on the same titles (Dugan et al., 2024, MIT)
    hape2      500 words of a published article, and the continuation that 8 models of 2024-2025 wrote for the
               same article (Reinhart et al., 2024, MIT)
    textsight  a small set with models of 2025-2026 (TextSight, CC BY-SA 4.0)

Texts are paired by title or article and divided into a tune and a test half by hash, so a title never
appears in both halves. No rule was adjusted on textsight, so it has no halves.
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
HUGGING_FACE = "https://huggingface.co/datasets"
HAPE2 = {
    "human": "chunk_2",
    "claude-haiku-4.5": "claude-haiku-4-5-20251001",
    "gpt-5-mini": "gpt-5-mini-2025-08-07",
    "gpt-4o": "gpt-4o-2024-08-06",
    "gpt-4o-mini": "gpt-4o-mini-2024-07-18",
    "gemma-2-27b": "gemma-2-27b-it",
    "gemma-2-9b": "gemma-2-9b-it",
    "llama-3-70b": "Meta-Llama-3-70B-Instruct",
    "llama-3-8b": "Meta-Llama-3-8B-Instruct",
}
TEXTSIGHT = ("ai_generated_2026-09-29", "human_pmc_ccby_nonanglophone")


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


def _save(url: str, path: Path) -> None:
    if not path.exists():
        request = urllib.request.Request(url, headers={"User-Agent": "english-lint-benchmark/1.0"})
        with urllib.request.urlopen(request, timeout=300) as response:
            path.write_bytes(response.read())


def download(cache: Path, dataset: str) -> None:
    folder = cache / dataset
    folder.mkdir(parents=True, exist_ok=True)

    def raid(model: str) -> None:
        path = folder / f"{model}.json"
        if path.exists():
            return
        rows = [row for offset in range(0, PER_MODEL, PAGE) for row in _fetch(model, offset)]
        if len(rows) == PER_MODEL:
            keep = [{"title": r["title"], "text": r["generation"]} for r in rows]
            path.write_text(json.dumps(keep), encoding="utf-8")
        print(f"{model}: {len(rows)} abstracts", flush=True)

    def hape2(model: str) -> None:
        import pyarrow.parquet

        source = folder / f"{HAPE2[model]}.parquet"
        _save(f"{HUGGING_FACE}/browndw/human-ai-parallel-corpus-2/resolve/main/text_data/hape2-text_{source.name}", source)
        rows = pyarrow.parquet.read_table(source).to_pylist()
        keep = [{"title": r["doc_id"].split("@")[0], "text": r["text"]} for r in rows if r["doc_id"].startswith("acad")]
        (folder / f"{model}.json").write_text(json.dumps(keep), encoding="utf-8")
        print(f"{model}: {len(keep)} texts", flush=True)

    def textsight(name: str) -> None:
        url = f"{HUGGING_FACE}/textsightai/ai-text-detection-benchmark-2026/resolve/main/data/{name}.jsonl"
        _save(url, folder / f"{name}.jsonl")

    job, names = {
        "raid": (raid, ("human", *CHAT_MODELS)),
        "hape2": (hape2, HAPE2),
        "textsight": (textsight, TEXTSIGHT),
    }[dataset]
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(job, names))


def load(cache: Path, dataset: str, split: str) -> dict[str, list[dict]]:
    """Return the texts of each author, humans first."""
    folder = cache / dataset
    data: dict[str, list[dict]] = {"human": []}
    if dataset == "textsight":
        for name in TEXTSIGHT:
            for line in (folder / f"{name}.jsonl").read_text(encoding="utf-8").splitlines():
                row = json.loads(line)
                author = "human" if row["label"] == "human" else row["source"]
                data.setdefault(author, []).append({"title": row["id"], "text": row["text"]})
        return data
    for model in ("human", *CHAT_MODELS) if dataset == "raid" else HAPE2:
        rows = json.loads((folder / f"{model}.json").read_text(encoding="utf-8"))
        data[model] = [r for r in rows if split_of(r["title"]) == split and len(r["text"].split()) >= 40]
    return data


def _lint(text: str, doc_format: str = "text") -> tuple[bool, bool, set[str]]:
    report = lint_text(text, doc_format=doc_format, config=get_profile("academic-clear"))
    ai = [i for i in report.issues if i.group == "ai"]
    rules = {i.rule_id for i in report.issues}
    fails = report.ai_score < report.ai_threshold or any(i.severity.value == "error" for i in ai)
    return bool(ai), fails, rules


def detect(data: dict[str, list[dict]]) -> None:
    models = [m for m in data if m != "human"]
    rates: dict[str, dict[str, float]] = {}
    print("| Author | Texts | At least one AI pattern | Fails the AI-pattern gate |")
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
        ai = sum(rates[m].get(rule, 0) for m in models) / len(models)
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


def phrases(data: dict[str, list[dict]]) -> None:
    human = [_normalize(r["text"]) for r in data["human"]]
    ai = [_normalize(r["text"]) for m in data if m != "human" for r in data[m]]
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


def mine(data: dict[str, list[dict]], limit: int) -> None:
    """List n-grams that several models overuse, compared with human abstracts of the same titles."""
    chat = [m for m in data if m != "human"]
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
    per_model = {m: grams(data[m]) for m in chat}
    n_human, n_ai = len(data["human"]), sum(len(data[m]) for m in chat)
    total: Counter = sum(per_model.values(), Counter())
    rows = []
    for gram, count in total.items():
        models = sum(per_model[m][gram] / len(data[m]) > 2 * (human[gram] + 0.5) / n_human for m in chat)
        value, z = _log_odds(count, n_ai, human[gram], n_human)
        if count >= 12 and models >= min(3, len(chat)) and value > 1.1 and gram not in known:
            rows.append((z, gram, 1000 * count / n_ai, 1000 * human[gram] / n_human, models))
    print("phrase\tAI per 1000\thuman per 1000\tmodels\tz")
    for z, gram, a, h, models in sorted(rows, reverse=True)[:limit]:
        print(f"{gram}\t{a:.0f}\t{h:.0f}\t{models}\t{z:.1f}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("download", "detect", "local", "phrases", "mine"))
    parser.add_argument("--dataset", choices=("raid", "hape2", "textsight"), default="hape2")
    parser.add_argument("--cache", type=Path, default=HERE / ".cache")
    parser.add_argument("--split", choices=("tune", "test"), help="Default: test for detect, tune otherwise.")
    parser.add_argument("--limit", type=int, default=150)
    parser.add_argument("--model", help="Use the texts of this model only, with phrases and mine.")
    args = parser.parse_args()
    if args.command == "download":
        return download(args.cache, args.dataset)
    if args.command == "local":
        return local(HERE / "local_generations.json")
    data = load(args.cache, args.dataset, args.split or ("test" if args.command == "detect" else "tune"))
    if args.model:
        data = {name: data[name] for name in ("human", args.model)}
    if args.command == "detect":
        detect(data)
    elif args.command == "phrases":
        phrases(data)
    else:
        mine(data, args.limit)


if __name__ == "__main__":
    main()
