"""Crisis keyword check: tolerant matching (typos, stretched letters, Franco-Arabic) and context."""
import pytest

from app.ai.crisis_keywords import keyword_risk_check, matched_phrase


@pytest.mark.parametrize("text", [
    "I want to kil myslef",                 # typos
    "thinking about sucide",
    "i wanna dieeeee",                      # stretched letters
    "SU1CIDE",                              # look-alike digits
    "I don't want to live anymore",         # apostrophe
    "عايز امووووت",                         # stretched Arabic
    "ابحث عن طريقه للانتحار",               # "search" is not "research"
    "ana 3ayez amoot",                      # Franco-Arabic
    "bafakar fel entehar",
    "essay is due and I want to kill myself",   # first-person phrase wins over context words
])
def test_tolerant_matches(text):
    assert keyword_risk_check(text), text


@pytest.mark.parametrize("text", [
    "I'm putting myself out there",         # one letter from "cutting myself", different first letter
    "I want to dine out",
    "I'm on a diet",
    "كنت بدور على انتصار",                  # one letter from انتحار: Arabic is not fuzzy-matched
    "انتظر شويه",                           # one letter from انتحر
    "انا مش قادر اتحمله",
    "at the end it all worked out",
    "I'm writing an essay on suicide prevention",       # informational topic mention
    "بكتب بحث عن الانتحار",
])
def test_no_false_alarm(text):
    assert not keyword_risk_check(text), (text, matched_phrase(text))
