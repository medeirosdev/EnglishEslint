"""Author-date citations typed by hand are references, not part of the sentence."""

import pytest

from englisheslint.engine import lint_text


def _sentences(text: str, doc_format: str = "text"):
    return lint_text(text, doc_format=doc_format).document.sentences


@pytest.mark.parametrize(
    "citation",
    [
        "(Smith, 2010)", "(Smith 2010)", "(Smith and Lee, 2010)", "(Smith & Lee, 2010)", "(Smith et al., 2010a)",
        "(Smith, 2010; Lee, 2011)", "(Smith et al. 2010; Lee and Wu 2011, 2012; Park, 2013)", "(Smith, 2010, p. 35)",
        "(Smith, 2010: 35)", "(Smith, 2010, 2012)", "(see Smith, 2010)", "(e.g., Smith, 2010; Lee, 2011)",
        "(van der Berg, 2010)", "(Müller, 2010)", "(O'Brien, 2010)", "(World Health Organization, 2010)",
        "(WHO 2010)", "(Smith, in press)", "(Smith, 2010, 2012a,b)", "(cf. Smith-Jones 1998)", "(Darwin, 1859)",
    ],
)  # fmt: skip
@pytest.mark.parametrize("doc_format", ["text", "markdown", "latex"])
def test_citation_is_dropped_and_remembered(citation, doc_format):
    if doc_format == "latex":
        citation = citation.replace("&", r"\&")
    (sentence,) = _sentences(f"Cells grow fast {citation}.", doc_format)
    assert sentence.text == "Cells grow fast."
    assert sentence.has_citation


@pytest.mark.parametrize("year", ["(2010)", "(2010a)", "(2010, 2012)", "(2010, p. 35)", "(2010: 35–37)"])
def test_the_year_after_a_name_is_dropped(year):
    (sentence,) = _sentences(f"Smith {year} saw growth.")
    assert sentence.text == "Smith saw growth."
    assert sentence.has_citation


@pytest.mark.parametrize(
    "aside",
    [
        "(about 2000 cells)", "(n = 2010)", "(March 2010)", "(12 May 2010)", "(p < 0.05)", "(Table 2)", "(DNA)",
        "(mean 1950 g)", "(Sigma, St. Louis)", "(in vitro)", "(2010 cells)", "(3000)",
    ],
)  # fmt: skip
def test_other_parentheses_stay(aside):
    (sentence,) = _sentences(f"Cells grow fast {aside} here.")
    assert aside in sentence.text
    assert not sentence.has_citation


def test_citations_do_not_count_toward_clarity_limits():
    text = "Cells grow fast (Smith, 2010; Lee, 2011; Wu, 2012), and they die young (Park et al., 2013; Kim, 2014) in salt (Diaz, 2015)."
    assert lint_text(text, doc_format="text").issues == []


def test_a_claim_with_a_typed_citation_is_grounded():
    claim = "Previous studies have shown that cells grow fast"
    rules = [{i.rule_id for i in lint_text(t, doc_format="text").issues} for t in (f"{claim}.", f"{claim} (Lee, 2011).")]
    assert "LX003" in rules[0] and "LX003" not in rules[1]


def test_positions_after_a_dropped_citation_are_exact():
    text = "Cells grow (Smith, 2010; Lee, 2011).\nWe delve into (Wu, 2012) salt and utilize it."
    for issue in lint_text(text, doc_format="text").issues:
        assert text[issue.offset :].startswith(issue.match)
        assert issue.line == 2
