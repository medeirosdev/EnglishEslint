"""Code-grounding rule: verifies paper references against real source code symbols."""

from __future__ import annotations

import re

from englisheslint.config import LintConfig
from englisheslint.models import CodeInventory, Document, Issue, RuleMeta, Severity
from englisheslint.rules.base import BaseRule

# Well-known external tools/frameworks/formats that should NOT be treated as missing project symbols
_EXTERNAL_TECH_TOKENS = frozenset(
    {
        "pytorch", "tensorflow", "numpy", "scipy", "pandas", "sklearn", "scikit_learn",
        "matplotlib", "fastapi", "flask", "django", "react", "nextjs", "nodejs", "docker",
        "kubernetes", "postgresql", "sqlite", "redis", "mongodb", "github", "gitlab",
        "latex", "bibtex", "pdflatex", "xelatex", "lualatex", "python", "python3", "pytest",
        "gcc", "clang", "cmake", "cargo", "rustc", "javac", "gradle", "maven", "npm", "npx",
        "uv", "pip", "pipx", "json", "yaml", "toml", "csv", "tsv", "xml", "html", "http",
        "https", "grpc", "rest", "cuda", "openmp", "mpi", "posix", "linux", "ubuntu",
        "macos", "windows", "utf8", "utf-8", "ascii", "ieee", "acm", "openai", "claude",
        "gemini", "huggingface", "transformers", "adamw", "sgd", "relu", "gelu", "softmax",
    }
)

_SYMBOL_LIKE_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_.]*(?:\(\))?$")


def _looks_like_code_symbol(token: str) -> bool:
    t = token.strip()
    if len(t) < 4 or " " in t or "/" in t or t.startswith("-"):
        return False
    if not _SYMBOL_LIKE_RE.match(t):
        return False
    base = t.rstrip("()").split(".")[-1]
    if base.lower() in _EXTERNAL_TECH_TOKENS:
        return False
    # Snake_case, CamelCase (with internal uppercase), or explicit function call foo()
    has_underscore = "_" in base
    has_camel = any(c.isupper() for c in base[1:]) and any(c.islower() for c in base)
    has_parens = t.endswith("()")
    return has_underscore or has_camel or has_parens


def symbols_in_prose(doc: Document, code_inventory: CodeInventory) -> set[str]:
    """Return the project symbols that the document mentions anywhere."""
    prose = " ".join(p.text for p in doc.paragraphs)
    words = set(re.findall(r"\w+", prose))
    return {
        sym
        for sym in code_inventory.symbols
        if len(sym) >= 4
        and (sym in words or (not sym.isidentifier() and re.search(rf"(?<!\w){re.escape(sym)}(?!\w)", prose)))
    }


class CodeGroundingRule(BaseRule):
    meta = RuleMeta(
        id="CG001",
        name="code-paper-grounding",
        category="code",
        default_severity=Severity.WARNING,
        description="Checks code references in the paper against real symbols when --code is provided.",
        why="LLMs often hallucinate function names in Methodology sections or stay overly vague without referencing real code.",
        example_bad="Using \\texttt{run_magic_optimizer()} when the repository actually defines \\texttt{adaptive_step()}.",
        example_good="Referencing actual implemented functions and classes from the linked codebase.",
    )

    def check(
        self,
        doc: Document,
        config: LintConfig,
        severity: Severity,
        code_inventory: CodeInventory | None = None,
    ) -> list[Issue]:
        if code_inventory is None or code_inventory.is_empty:
            return []

        issues: list[Issue] = []
        symbols_lower = {s.lower() for s in code_inventory.symbols}
        matched_symbols: set[str] = set()

        # 1. Verify explicit inline code tokens (\texttt{...} / `...`)
        seen_missing: set[str] = set()
        for line_no, raw_token, sec_title in doc.code_tokens:
            if not _looks_like_code_symbol(raw_token):
                continue
            clean = raw_token.rstrip("()")
            leaf = clean.split(".")[-1]
            if clean in code_inventory.symbols or leaf in code_inventory.symbols:
                matched_symbols.add(leaf)
            elif clean.lower() in symbols_lower or leaf.lower() in symbols_lower:
                matched_symbols.add(leaf)
            elif leaf.lower() not in config.ignore_terms and leaf not in seen_missing:
                seen_missing.add(leaf)
                issues.append(
                    Issue(
                        rule_id=self.meta.id,
                        severity=severity,
                        line=line_no,
                        section=sec_title,
                        message=f'Code symbol "{raw_token}" not found in provided --code files.',
                        suggestion="Verify the identifier name against your source code or add it to ignore_terms if external.",
                    )
                )

        # 2. Check if any known project symbol appears in prose (even outside \texttt)
        matched_symbols |= symbols_in_prose(doc, code_inventory)

        # 3. If a Methodology / Implementation section exists (>=80 words) with zero code references, advise grounding
        method_secs = [s for s in doc.sections if s.kind == "methodology" and s.word_count >= 80]
        if method_secs and len(matched_symbols) == 0:
            sec = method_secs[0]
            sample = ", ".join(sorted(s for s in code_inventory.symbols if "." not in s)[:5])
            issues.append(
                Issue(
                    rule_id=self.meta.id,
                    severity=Severity.INFO,
                    line=sec.line,
                    end_line=sec.end_line,
                    section=sec.title,
                    message=f'Section "{sec.title}" does not reference any symbols from the provided codebase.',
                    suggestion=f"Ground the technical explanation using concrete names from your code (e.g., {sample}).",
                )
            )

        return issues
