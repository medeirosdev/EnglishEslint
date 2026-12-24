"""Configuration and academic profiles for EnglishEslint."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from englisheslint.models import Severity


@dataclass
class LintConfig:
    profile: str = "academic-clear"
    min_score: int = 85
    fail_on_errors: bool = True
    max_sentence_words: int = 28
    error_sentence_words: int = 40
    max_paragraph_words: int = 150
    max_paragraph_sentences: int = 8
    max_fk_grade: float = 15.5
    min_burstiness_std: float = 3.8
    max_commas_per_sentence: int = 4
    max_em_dashes_per_paragraph: int = 1
    max_em_dashes_per_500_words: int = 2
    max_consecutive_passive: int = 3
    max_consecutive_transitions: int = 2
    abstract_min_words: int = 80
    abstract_max_words: int = 250
    allow_contractions: bool = False
    allow_heavy_lists: bool = False
    allow_abstract_citations: bool = False
    max_abstract_conclusion_overlap: float = 0.50
    rule_overrides: dict[str, str] = field(default_factory=dict)  # rule_id -> off|info|warning|error
    custom_banlist: dict[str, str] = field(default_factory=dict)  # phrase -> suggestion
    ignore_terms: set[str] = field(default_factory=set)

    def is_rule_enabled(self, rule_id: str) -> bool:
        override = self.rule_overrides.get(rule_id.upper())
        if override is None:
            override = self.rule_overrides.get(rule_id)
        return override != "off"

    def resolve_severity(self, rule_id: str, default: Severity) -> Severity | None:
        override = self.rule_overrides.get(rule_id.upper()) or self.rule_overrides.get(rule_id)
        if override is None:
            return default
        override_l = override.lower().strip()
        if override_l in ("off", "false", "disabled", "none"):
            return None
        mapping = {
            "error": Severity.ERROR,
            "warning": Severity.WARNING,
            "warn": Severity.WARNING,
            "info": Severity.INFO,
        }
        return mapping.get(override_l, default)


PROFILES: dict[str, dict] = {
    "academic-clear": {
        "profile": "academic-clear",
        "min_score": 85,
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
        "min_score": 85,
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
        "min_score": 82,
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


def _parse_simple_yaml(text: str) -> dict:
    """Zero-dependency parser for flat & 1-level nested YAML config files."""
    data: dict = {}
    current_section: str | None = None
    for raw_line in text.splitlines():
        # Strip comments outside quotes
        line = raw_line.split("#", 1)[0].rstrip()
        if not line.strip():
            continue
        indent = len(line) - len(line.lstrip(" "))
        stripped = line.strip()

        if indent == 0:
            if ":" not in stripped:
                continue
            key, _, rest = stripped.partition(":")
            key = key.strip()
            rest = rest.strip()
            if rest == "":
                current_section = key
                data[key] = {}
            elif rest.startswith("[") and rest.endswith("]"):
                inner = rest[1:-1].strip()
                data[key] = [_parse_scalar(x) for x in inner.split(",") if x.strip()] if inner else []
                current_section = None
            else:
                data[key] = _parse_scalar(rest)
                current_section = None
        elif current_section is not None:
            if stripped.startswith("- "):
                if isinstance(data[current_section], dict) and not data[current_section]:
                    data[current_section] = []
                if isinstance(data[current_section], list):
                    data[current_section].append(_parse_scalar(stripped[2:]))
            elif ":" in stripped:
                subkey, _, subval = stripped.partition(":")
                if not isinstance(data[current_section], dict):
                    data[current_section] = {}
                data[current_section][subkey.strip().strip('"\'')] = _parse_scalar(subval)
    return data


def find_config_file(start_dir: Path | None = None) -> Path | None:
    cur = (start_dir or Path.cwd()).resolve()
    for directory in (cur, *cur.parents):
        for fname in CONFIG_FILENAMES:
            candidate = directory / fname
            if candidate.is_file():
                return candidate
    return None


def load_config(
    config_path: Path | None = None,
    profile_override: str | None = None,
    search_dir: Path | None = None,
) -> LintConfig:
    path = config_path or find_config_file(search_dir)
    raw: dict = {}
    if path is not None and path.is_file():
        content = path.read_text(encoding="utf-8")
        if path.suffix == ".json":
            raw = json.loads(content)
        else:
            raw = _parse_simple_yaml(content)

    profile_name = profile_override or raw.get("profile", "academic-clear")
    cfg = get_profile(profile_name)

    scalar_fields = (
        "min_score",
        "fail_on_errors",
        "max_sentence_words",
        "error_sentence_words",
        "max_paragraph_words",
        "max_paragraph_sentences",
        "max_fk_grade",
        "min_burstiness_std",
        "max_commas_per_sentence",
        "max_em_dashes_per_paragraph",
        "max_em_dashes_per_500_words",
        "max_consecutive_passive",
        "max_consecutive_transitions",
        "abstract_min_words",
        "abstract_max_words",
        "allow_contractions",
        "allow_heavy_lists",
        "allow_abstract_citations",
        "max_abstract_conclusion_overlap",
    )
    for field_name in scalar_fields:
        if field_name in raw:
            setattr(cfg, field_name, raw[field_name])

    if isinstance(raw.get("rules"), dict):
        cfg.rule_overrides.update({str(k).upper(): str(v).lower() for k, v in raw["rules"].items()})

    if isinstance(raw.get("custom_banlist"), dict):
        cfg.custom_banlist.update({str(k).lower(): str(v) for k, v in raw["custom_banlist"].items()})

    if isinstance(raw.get("ignore_terms"), list):
        cfg.ignore_terms.update({str(x).lower() for x in raw["ignore_terms"]})

    return cfg
