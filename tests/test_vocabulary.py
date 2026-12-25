"""Every vocabulary entry is found, and nothing is counted twice."""

import re

import pytest

from englisheslint.config import get_profile
from englisheslint.engine import lint_text
from englisheslint.lexicons import academic_data as lex
from englisheslint.models import Severity


def _found(text: str, rule: str, **kwargs):
    return [i for i in lint_text(text, doc_format="text", **kwargs).issues if i.rule_id == rule]


@pytest.mark.parametrize(
    ("rule", "phrase"),
    [
        (rule, phrase)
        for rule, words in (
            ("AI001", lex.AI_CLICHES),
            ("AI003", lex.WEAK_HEDGES),
            ("AI004", lex.ZOMBIE_NOUNS),
            ("AI005", lex.INFLATED_WORDS),
            ("AI006", lex.EMPTY_INTENSIFIERS),
        )
        for phrase in words
    ],
)
def test_every_listed_phrase_is_found_once(rule, phrase):
    for text in (f"The group {phrase} cells here.", f"{phrase.capitalize()} cells here.", f"See “{phrase}”, here."):
        issues = _found(text, rule)
        assert len(issues) == 1, text
        assert text[issues[0].offset :].lower().startswith(issues[0].match.lower())


@pytest.mark.parametrize("phrase", sorted(lex.AI_CLICHES))
def test_isolated_cliches_are_errors_only_if_people_avoid_them(phrase):
    expected = Severity.WARNING if phrase in lex.ALSO_HUMAN else Severity.ERROR
    assert _found(f"The group saw {phrase} cells here.", "AI001")[0].severity is expected


def test_the_lists_do_not_overlap():
    assert lex.ALSO_HUMAN <= set(lex.AI_CLICHES)
    lists = [lex.AI_CLICHES, lex.WEAK_HEDGES, lex.ZOMBIE_NOUNS, lex.INFLATED_WORDS, lex.EMPTY_INTENSIFIERS]
    phrases = [p for words in lists for p in words]
    assert len(phrases) == len(set(phrases))
    names = [name for name, _, _ in lex.OVERUSED_BY_AI]
    assert len(names) == len(set(names))


SAMPLES = {
    "implications": "It has practical implications.",
    "valuable": "It is a valuable resource.",
    "insights into": "It offers insights into cells.",
    "contributes to": "It contributes to the understanding of cells.",
    "overall": "Overall, cells grew.",
    "additionally": "Additionally, cells grew.",
    "accuracy and efficiency": "It wins on accuracy and efficiency.",
    "findings": "These findings hold.",
    "novel approach": "We show a novel framework for cells.",
    "the field of": "It is new in the field of optics.",
    "shed light on": "It sheds new light on cells.",
    "comprehensive": "We give a comprehensive list.",
    "demonstrate the effectiveness": "We demonstrate the efficacy of it.",
    "pave the way": "It paves the way for cells.",
    "leverages": "It leverages cells.",
    "utilizes": "It utilizes cells.",
    "promising": "It is a promising avenue.",
    "wide range of": "It has a wide range of uses.",
    "enhance": "It enhances growth.",
    "potential to": "It has the potential to grow.",
    "making it": "It is small, making it ideal here.",
    "trailing -ing clause": "Cells grew, highlighting a gap.",
    "crucial": "Water is absolutely essential for growth.",
    "interplay": "We study the interplay of cells.",
    "nuanced": "The view is nuanced.",
    "intricate": "The shape is intricate.",
    "tailored": "We gave tailored doses.",
    "foster": "It fosters growth.",
    "further research": "Further research is needed.",
    "these challenges": "We met these challenges.",
    "advancements": "We saw advancements.",
    "closing signpost": "In conclusion, cells grew.",
    "complexities": "We saw the complexities.",
    "holistic": "The plan is holistic.",
    "landscape": "It changed the regulatory landscape.",
    "ensuring that": "We acted, ensuring that cells grew.",
    "despite these": "Despite these advances, cells died.",
    "continues to": "The colony continues to evolve.",
    "deeper understanding": "We need a deeper understanding.",
    "can significantly": "It can significantly change growth.",
    "not merely": "It is not merely a cell.",
    "mitigate": "It mitigates harm.",
    "robust": "The result is robust.",
    "highlight the importance": "It highlights the critical importance of water.",
    "by leveraging": "We won by integrating cells.",
    "synergy": "The drugs were synergistic.",
    "represents a": "It represents a significant step.",
    "careful consideration": "It needs careful consideration.",
    "translate into": "Gains translate into growth.",
    "will be essential": "Water will be essential here.",
    "scalable": "The tool is scalable.",
    "holds promise": "It holds great promise.",
    "across contexts": "It works across diverse groups.",
    "beyond": "Beyond growth, cells moved.",
    "while maintaining": "It grew while maintaining shape.",
    "shaping": "It shapes our view.",
    "inform": "It informs policy here.",
}


@pytest.mark.parametrize("name", [name for name, _, _ in lex.OVERUSED_BY_AI])
def test_every_stock_phrase_matches_and_needs_company(name):
    sentence = SAMPLES[name]
    pattern = next(p for n, p, _ in lex.OVERUSED_BY_AI if n == name)
    assert re.search(rf"(?<!\w)(?:{pattern})(?!\w)", sentence, re.IGNORECASE)
    assert not _found(sentence, "AI007")
    company = [SAMPLES[n] for n in ("interplay", "advancements", "scalable") if n != name][:2]
    issues = _found(" ".join([sentence, *company]), "AI007")
    assert issues and issues[0].offset < len(sentence)


def _stack(count: int, words: int = 0) -> str:
    names = ("interplay", "advancements", "scalable", "mitigate", "holistic", "tailored")
    return " ".join(SAMPLES[n] for n in names[:count]) + " " + "The queue holds ten items. " * (words // 5)


@pytest.mark.parametrize(
    ("words", "count", "severity"),
    [
        (0, 2, None), (0, 3, Severity.ERROR),
        (600, 2, None), (600, 3, Severity.WARNING), (600, 4, Severity.ERROR),
        (2000, 3, Severity.WARNING), (2000, 4, Severity.WARNING), (2000, 5, Severity.ERROR),
    ],
)  # fmt: skip
def test_longer_texts_need_more_stock_phrases_for_an_error(words, count, severity):
    assert {i.severity for i in _found(_stack(count, words), "AI007")} == ({severity} if severity else set())


def test_a_cliche_people_use_is_an_error_near_other_stock_phrases():
    alone = "The paradigm shift took years."
    assert _found(alone, "AI001")[0].severity is Severity.WARNING
    assert _found(f"{alone} {_stack(2)}", "AI001")[0].severity is Severity.ERROR
    assert {i.severity for i in _found(f"{alone} It had a pivotal role.", "AI001")} == {Severity.ERROR}
    far = "The queue holds ten items. " * 60
    assert {i.severity for i in _found(f"{alone} {far} It had a pivotal role.", "AI001")} == {Severity.WARNING}


@pytest.mark.parametrize("level", ["error", "warning", "info"])
def test_a_configured_severity_wins_over_the_isolation_check(level):
    config = get_profile("academic-clear")
    config.rule_overrides = {"AI001": level}
    assert _found("The paradigm shift took years.", "AI001", config=config)[0].severity.value == level


def test_one_phrase_does_not_count_as_two():
    # "nuanced understanding" also matches "nuanced" and "deeper understanding"
    assert not _found("A nuanced understanding helps. It is scalable.", "AI007")


def test_ignored_terms_leave_the_stack():
    config = get_profile("academic-clear")
    config.ignore_terms = {"interplay"}
    assert not _found(_stack(3), "AI007", config=config)


def test_code_does_not_count_toward_the_stack():
    text = "The `scalable` flag is on. We study the interplay of cells. We saw advancements."
    assert not [i for i in lint_text(text, doc_format="markdown").issues if i.rule_id == "AI007"]
