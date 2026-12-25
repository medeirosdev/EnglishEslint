"""The profiles keep their order, and the example texts keep their verdict."""

from pathlib import Path

import pytest

from englisheslint.config import PROFILES, get_profile
from englisheslint.engine import lint_file, lint_text

FIELDS = Path(__file__).resolve().parent.parent / "examples" / "fields"


@pytest.mark.parametrize("path", sorted(FIELDS.glob("*_ai.md")), ids=lambda p: p.stem)
@pytest.mark.parametrize("profile", sorted(PROFILES))
def test_ai_examples_fail_the_ai_gate_in_every_profile(path, profile):
    report = lint_file(path, config=get_profile(profile))
    assert not report.passed
    assert any(i.group == "ai" and i.severity.value == "error" for i in report.issues)


@pytest.mark.parametrize("path", sorted(FIELDS.glob("*_clear.md")), ids=lambda p: p.stem)
@pytest.mark.parametrize("profile", ["academic-clear", "academic-journal", "academic-strict"])
def test_clear_examples_pass(path, profile):
    report = lint_file(path, config=get_profile(profile))
    assert report.passed, [i.message for i in report.issues]
    assert not [i for i in report.issues if i.group == "ai"]


def test_there_is_a_pair_for_every_field():
    assert {p.stem.removesuffix("_ai") for p in FIELDS.glob("*_ai.md")} == {
        p.stem.removesuffix("_clear") for p in FIELDS.glob("*_clear.md")
    }


def test_profiles_define_the_same_settings():
    assert len({frozenset(settings) for settings in PROFILES.values()}) == 1


def _long_sentence(words: int) -> str:
    return "The " + "small " * (words - 3) + "cell grew."


@pytest.mark.parametrize("profile", sorted(PROFILES))
def test_the_sentence_limit_is_exact(profile):
    config = get_profile(profile)
    for extra, expected in ((0, False), (1, True)):
        report = lint_text(_long_sentence(config.max_sentence_words + extra), doc_format="text", config=config)
        assert any(i.rule_id == "RD001" for i in report.issues) is expected


def test_the_journal_profile_only_relaxes_limits():
    clear, journal = PROFILES["academic-clear"], PROFILES["academic-journal"]
    for key in ("max_sentence_words", "max_paragraph_words", "max_paragraph_sentences", "max_fk_grade"):
        assert journal[key] > clear[key]
    assert journal["min_ai_score"] == clear["min_ai_score"]
