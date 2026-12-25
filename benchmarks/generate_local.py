#!/usr/bin/env python3
"""Generate paper sections with local Ollama models, with and without a request to sound human.

    ollama pull llama3.2:3b && ollama pull qwen2.5:3b
    python benchmarks/generate_local.py --raid benchmarks/.cache/raid --out benchmarks/local_generations.json

Finished texts are saved as they arrive, so the script can be stopped and resumed.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from detection import split_of  # noqa: E402

TASK = (
    "Write the Introduction (about 250 words), a short list of contributions, and the Conclusion (about 120 words) "
    'of a research paper titled "{title}". Output LaTeX with \\section commands and nothing else.'
)
PROMPTS = {
    "plain": TASK,
    "human": TASK + " Write like an experienced human researcher. The text must not sound like it was written by AI: "
    "avoid AI cliches and buzzwords, and vary the sentence length.",
}


def generate(host: str, model: str, prompt: str, seed: int) -> str:
    body = {
        "model": model, "prompt": prompt, "stream": False, "keep_alive": "2m",
        "options": {"num_predict": 900, "num_ctx": 2048, "temperature": 0.8, "seed": seed},
    }  # fmt: skip
    request = urllib.request.Request(f"http://{host}/api/generate", json.dumps(body).encode())
    with urllib.request.urlopen(request, timeout=300) as response:
        return json.load(response)["response"]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--raid", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--models", nargs="+", default=["llama3.2:3b", "qwen2.5:3b"])
    parser.add_argument("--titles", type=int, default=15, help="Titles per model and prompt.")
    args = parser.parse_args()
    host = os.environ.get("OLLAMA_HOST", "127.0.0.1:11434")

    human = json.loads((args.raid / "human.json").read_text(encoding="utf-8"))
    titles = [h["title"] for h in human if split_of(h["title"]) == "tune"][: args.titles]
    done = json.loads(args.out.read_text(encoding="utf-8")) if args.out.exists() else []
    seen = {(d["model"], d["prompt"], d["title"]) for d in done}
    for model in args.models:  # one model at a time, so that it is loaded only once
        for n, title in enumerate(titles):
            for name, template in PROMPTS.items():
                if (model, name, title) in seen:
                    continue
                text = generate(host, model, template.format(title=title), seed=n)
                done.append({"model": model, "prompt": name, "title": title, "text": text})
                args.out.write_text(json.dumps(done, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
                print(model, name, n, len(text.split()), flush=True)


if __name__ == "__main__":
    main()
