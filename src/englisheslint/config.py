"""Configuration and academic profiles for EnglishEslint."""

from __future__ import annotations

import difflib
import json
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path

from englisheslint.models import Severity


@dataclass
class LintConfig:
    profile: str = "academic-clear"
    min_ai_score: int = 90
    min_clarity_score: int = 80
    fail_on_errors: bool = True
    max_sentence_words: int = 32
    error_sentence_words: int = 0  # 0 = never an error
    max_paragraph_words: int = 165
    max_paragraph_sentences: int = 8
    max_fk_grade: float = 16.5
    min_burstiness_std: float = 3.8
    max_commas_per_sentence: int = 5
    max_em_dashes_per_paragraph: int = 1
    max_em_dashes_per_500_words: int = 2
    max_consecutive_passive: int = 3
    max_consecutive_transitions: int = 2
    abstract_min_words: int = 60
    abstract_max_words: int = 300
    allow_contractions: bool = False
    allow_heavy_lists: bool = False
    allow_abstract_citations: bool = False
    max_abstract_conclusion_overlap: float = 0.50
    rule_overrides: dict[str, str] = field(default_factory=dict)  # rule_id -> off|info|warning|error
    custom_banlist: dict[str, str] = field(default_factory=dict)  # phrase -> suggestion
    ignore_terms: set[str] = field(default_factory=set)

    @property
    def min_score(self) -> int:
        return min(self.min_ai_score, self.min_clarity_score)

    @min_score.setter
    def min_score(self, value: int) -> None:
        self.min_ai_score = self.min_clarity_score = value

    def is_rule_enabled(self, rule_id: str) -> bool:
        return self.resolve_severity(rule_id, Severity.INFO) is not None

    def resolve_severity(self, rule_id: str, default: Severity) -> Severity | None:
        """Return the effective severity of a rule, or None when it is off."""
        override = self.rule_overrides.get(rule_id.upper())
        if override is None:
            return default
        return _SEVERITIES.get(override.lower().strip(), default)


class ConfigError(ValueError):
    """The configuration file is invalid."""


_SEVERITIES: dict[str, Severity | None] = {
    "error": Severity.ERROR,
    "warning": Severity.WARNING,
    "warn": Severity.WARNING,
    "info": Severity.INFO,
    "off": None,
    "false": None,
    "disabled": None,
    "none": None,
}

PROFILES: dict[str, dict] = {
    # Limits sit near or above the 90th percentile of human papers (see benchmarks/RESULTS.md)
    "academic-clear": {
        "profile": "academic-clear",
        "min_ai_score": 90,
        "min_clarity_score": 80,
        "fail_on_errors": True,
        "max_sentence_words": 32,
        "error_sentence_words": 0,
        "max_paragraph_words": 165,
        "max_paragraph_sentences": 8,
        "max_fk_grade": 16.5,
        "min_burstiness_std": 3.8,
        "max_commas_per_sentence": 5,
        "max_em_dashes_per_paragraph": 1,
        "max_em_dashes_per_500_words": 2,
        "max_consecutive_passive": 3,
        "max_consecutive_transitions": 2,
        "abstract_min_words": 60,
        "abstract_max_words": 300,
        "allow_contractions": False,
        "allow_heavy_lists": False,
        "allow_abstract_citations": False,
        "max_abstract_conclusion_overlap": 0.50,
    },
    # The same idea for the life and social sciences, where published papers use longer sentences and paragraphs
    "academic-journal": {
        "profile": "academic-journal",
        "min_ai_score": 90,
        "min_clarity_score": 80,
        "fail_on_errors": True,
        "max_sentence_words": 41,
        "error_sentence_words": 0,
        "max_paragraph_words": 210,
        "max_paragraph_sentences": 10,
        "max_fk_grade": 18.5,
        "min_burstiness_std": 3.8,
        "max_commas_per_sentence": 5,
        "max_em_dashes_per_paragraph": 2,
        "max_em_dashes_per_500_words": 3,
        "max_consecutive_passive": 3,
        "max_consecutive_transitions": 2,
        "abstract_min_words": 60,
        "abstract_max_words": 350,
        "allow_contractions": False,
        "allow_heavy_lists": False,
        "allow_abstract_citations": False,
        "max_abstract_conclusion_overlap": 0.50,
    },
    # Stricter than most published papers; meant for text that will be rewritten until it passes
    "academic-strict": {
        "profile": "academic-strict",
        "min_ai_score": 90,
        "min_clarity_score": 85,
        "fail_on_errors": True,
        "max_sentence_words": 28,
        "error_sentence_words": 40,
        "max_paragraph_words": 150,
        "max_paragraph_sentences": 8,
        "max_fk_grade": 15.5,
        "min_burstiness_std": 3.8,
        "max_commas_per_sentence": 4,
        "max_em_dashes_per_paragraph": 1,
        "max_em_dashes_per_500_words": 2,
        "max_consecutive_passive": 3,
        "max_consecutive_transitions": 2,
        "abstract_min_words": 80,
        "abstract_max_words": 250,
        "allow_contractions": False,
        "allow_heavy_lists": False,
        "allow_abstract_citations": False,
        "max_abstract_conclusion_overlap": 0.50,
    },
    "academic-simple": {
        "profile": "academic-simple",
        "min_ai_score": 90,
        "min_clarity_score": 85,
        "fail_on_errors": True,
        "max_sentence_words": 22,
        "error_sentence_words": 32,
        "max_paragraph_words": 115,
        "max_paragraph_sentences": 6,
        "max_fk_grade": 12.5,
        "min_burstiness_std": 3.5,
        "max_commas_per_sentence": 3,
        "max_em_dashes_per_paragraph": 1,
        "max_em_dashes_per_500_words": 1,
        "max_consecutive_passive": 2,
        "max_consecutive_transitions": 2,
        "abstract_min_words": 70,
        "abstract_max_words": 220,
        "allow_contractions": False,
        "allow_heavy_lists": False,
        "allow_abstract_citations": False,
        "max_abstract_conclusion_overlap": 0.45,
    },
    "report-tech": {
        "profile": "report-tech",
        "min_ai_score": 90,
        "min_clarity_score": 82,
        "fail_on_errors": True,
        "max_sentence_words": 26,
        "error_sentence_words": 38,
        "max_paragraph_words": 140,
        "max_paragraph_sentences": 7,
        "max_fk_grade": 14.5,
        "min_burstiness_std": 3.2,
        "max_commas_per_sentence": 4,
        "max_em_dashes_per_paragraph": 1,
        "max_em_dashes_per_500_words": 2,
        "max_consecutive_passive": 3,
        "max_consecutive_transitions": 2,
        "abstract_min_words": 50,
        "abstract_max_words": 250,
        "allow_contractions": True,
        "allow_heavy_lists": True,
        "allow_abstract_citations": True,
        "max_abstract_conclusion_overlap": 0.55,
    },
}

CONFIG_FILENAMES = (
    ".englisheslint.yml",
    ".englisheslint.yaml",
    ".englisheslint.json",
)


def get_profile(name: str) -> LintConfig:
    if name not in PROFILES:
        valid = ", ".join(sorted(PROFILES))
        raise ValueError(f"Unknown profile '{name}'. Available profiles: {valid}")
    return LintConfig(**PROFILES[name])


def _parse_scalar(value: str):
    v = value.strip()
    if (v.startswith('"') and v.endswith('"')) or (v.startswith("'") and v.endswith("'")):
        return v[1:-1]
    low = v.lower()
    if low == "true":
        return True
    if low == "false":
        return False
    try:
        return int(v)
    except ValueError:
        pass
    try:
        return float(v)
    except ValueError:
        pass
    return v


def _split_unquoted(text: str, separator: str) -> list[str]:
    """Split on a separator, ignoring separators inside quoted scalars."""
    parts = [""]
    quote = ""
    for ch in text:
        if quote:
            quote = "" if ch == quote else quote
        elif ch in "\"'" and not parts[-1].strip():
            quote = ch  # a quote only opens a string at the start of a scalar
        elif ch == separator:
            parts.append("")
            continue
        parts[-1] += ch
    return parts


def _strip_yaml_comment(line: str) -> str:
    quote = ""
    for i, ch in enumerate(line):
        if quote:
            quote = "" if ch == quote else quote
        elif ch in "\"'" and (i == 0 or line[i - 1] in " \t[,:"):
            quote = ch
        elif ch == "#" and (i == 0 or line[i - 1] in " \t"):
            return line[:i].rstrip()
    return line.rstrip()


def _split_key(entry: str, line_no: int) -> tuple[str, str]:
    parts = _split_unquoted(entry, ":")
    if len(parts) < 2 or not parts[0].strip():
        raise ConfigError(f"line {line_no}: expected 'key: value', found '{entry}'")
    return str(parts[0].strip().strip("\"'")), entry[len(parts[0]) + 1 :].strip()


def _parse_simple_yaml(text: str) -> dict:
    """Zero-dependency parser for flat and 1-level nested YAML config files."""
    data: dict = {}
    section: str | None = None
    for line_no, raw_line in enumerate(text.lstrip("\ufeff").splitlines(), start=1):
        line = _strip_yaml_comment(raw_line)
        entry = line.strip()
        if not entry or entry in ("---", "..."):
            continue
        is_item = entry == "-" or entry.startswith("- ")
        if line[0] not in " \t" and not is_item:
            key, rest = _split_key(entry, line_no)
            if key in data:
                raise ConfigError(f"line {line_no}: duplicate key '{key}'")
            section = None
            if rest == "":
                section = key
                data[key] = None
            elif rest == "{}":
                data[key] = {}
            elif rest.startswith("[") and rest.endswith("]"):
                data[key] = [_parse_scalar(x) for x in _split_unquoted(rest[1:-1], ",") if x.strip()]
            else:
                data[key] = _parse_scalar(rest)
            continue
        if section is None:
            raise ConfigError(f"line {line_no}: unexpected indentation: '{entry}'")
        if data[section] is None:
            data[section] = [] if is_item else {}
        if is_item != isinstance(data[section], list):
            raise ConfigError(f"line {line_no}: '{section}' mixes list items and 'key: value' pairs")
        if is_item:
            data[section].append(_parse_scalar(entry[1:]))
        else:
            subkey, subvalue = _split_key(entry, line_no)
            data[section][subkey] = _parse_scalar(subvalue)
    return data


def find_config_file(start_dir: Path | None = None) -> Path | None:
    cur = (start_dir or Path.cwd()).resolve()
    for directory in (cur, *cur.parents):
        for fname in CONFIG_FILENAMES:
            candidate = directory / fname
            if candidate.is_file():
                return candidate
    return None


def _hint(name: str, options: Iterable[str]) -> str:
    close = difflib.get_close_matches(name, list(options), n=1)
    return f" (did you mean '{close[0]}'?)" if close else ""


def _validate(raw: dict) -> list[str]:
    from englisheslint.rules import RULES_BY_ID  # rules import this module

    problems: list[str] = []
    settings = PROFILES["academic-clear"]
    known = [*settings, "min_score", "rules", "custom_banlist", "ignore_terms"]
    for key, value in raw.items():
        if key not in known:
            problems.append(f"unknown setting '{key}'{_hint(str(key), known)}")
        elif key == "profile":
            if value not in PROFILES:
                valid = ", ".join(sorted(PROFILES))
                problems.append(f"unknown profile '{value}'; available: {valid}{_hint(str(value), PROFILES)}")
        elif key in settings or key == "min_score":
            if isinstance(settings.get(key), bool):
                if not isinstance(value, bool):
                    problems.append(f"'{key}' must be true or false, not '{value}'")
            elif isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value < float("inf"):
                problems.append(f"'{key}' must be a non-negative number, not '{value}'")
        elif value is None:
            continue
        elif key == "ignore_terms":
            if not isinstance(value, list):
                problems.append("'ignore_terms' must be a list")
        elif not isinstance(value, dict):
            problems.append(f"'{key}' must contain 'key: value' pairs")
        elif key == "rules":
            for rule_id, severity in value.items():
                if str(rule_id).upper() not in RULES_BY_ID:
                    problems.append(f"unknown rule '{rule_id}'{_hint(str(rule_id).upper(), RULES_BY_ID)}")
                if str(severity).lower() not in _SEVERITIES:
                    options = ("off", "info", "warning", "error")
                    problems.append(
                        f"invalid severity '{severity}' for {rule_id}; use {', '.join(options)}"
                        f"{_hint(str(severity).lower(), options)}"
                    )
    return problems


def load_config(
    config_path: Path | None = None,
    profile_override: str | None = None,
    search_dir: Path | None = None,
) -> LintConfig:
    """Load and validate the project configuration. Raises ConfigError when it is invalid."""
    if config_path is not None and not config_path.is_file():
        raise ConfigError(f"Config file not found: {config_path}")
    path = config_path or find_config_file(search_dir)
    raw: dict = {}
    if path is not None:
        try:
            content = path.read_text(encoding="utf-8")
            raw = json.loads(content) if path.suffix == ".json" else _parse_simple_yaml(content)
        except (OSError, ValueError) as exc:  # includes JSON, Unicode and ConfigError
            raise ConfigError(f"Invalid config {path}: {exc}") from exc
        if not isinstance(raw, dict):
            raise ConfigError(f"Invalid config {path}: expected 'key: value' settings")
        if problems := _validate(raw):
            raise ConfigError(f"Invalid config {path}:" + "".join(f"\n  - {p}" for p in problems))

    cfg = get_profile(profile_override or raw.get("profile", "academic-clear"))
    if "min_score" in raw:  # shorthand for both scores
        cfg.min_score = raw["min_score"]
    for name in PROFILES["academic-clear"]:
        if name in raw and name != "profile":
            setattr(cfg, name, raw[name])

    cfg.rule_overrides.update({str(k).upper(): str(v).lower() for k, v in (raw.get("rules") or {}).items()})
    cfg.custom_banlist.update({str(k).lower(): str(v) for k, v in (raw.get("custom_banlist") or {}).items() if k})
    cfg.ignore_terms.update(str(x).lower() for x in raw.get("ignore_terms") or [])
    return cfg
