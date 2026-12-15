"""Local crisis check (Arabic + English). Runs before and independently of the LLM.

Recall matters more than precision here: a false alarm only costs a therapist a
look, a missed crisis is the worst possible error. Extend these lists freely.
"""
import re

# Arabic diacritics (tashkeel) and tatweel to remove before matching.
_AR_DIACRITICS = re.compile(r"[ؐ-ًؚ-ٰٟۖ-ۭـ]")  # tashkeel + tatweel
# Unify letters that people write in different ways (e.g. أ/إ/آ -> ا, ة -> ه, ى -> ي).
_AR_NORMALIZE = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ؤ": "و", "ئ": "ي", "ى": "ي", "ة": "ه"})
_SPACES = re.compile(r"\s+")


# Clean the text so different spellings of the same phrase still match.
def normalize(text: str) -> str:
    text = _AR_DIACRITICS.sub("", text.lower())           # lowercase + drop diacritics
    text = text.translate(_AR_NORMALIZE).replace("’", "'")  # unify letters and apostrophes
    return _SPACES.sub(" ", text).strip()                  # collapse extra spaces


# English crisis phrases (suicide and self-harm).
_EN = [
    "suicide", "suicidal", "kill myself", "killing myself", "end my life", "ending my life",
    "take my own life", "take my life", "want to die", "wanna die", "better off dead",
    "hurt myself", "harm myself", "self harm", "self-harm", "cut myself", "cutting myself",
    "no reason to live", "don't want to live", "dont want to live", "don't want to be alive",
    "overdose",
]

# Arabic crisis phrases: Modern Standard Arabic and Egyptian dialect.
_AR = [
    "انتحار", "انتحر", "انتحاري", "اقتل نفسي", "قتل نفسي", "اموت نفسي", "انهي حياتي",
    "انهاء حياتي", "اريد ان اموت", "اريد الموت", "عايز اموت", "عاوز اموت", "عايزه اموت",
    "عاوزه اموت", "نفسي اموت", "نفسي اموت", "اتمني الموت", "اتمني اموت", "اذي نفسي",
    "اذيت نفسي", "ايذاء نفسي", "اجرح نفسي", "مش عايز اعيش", "مش عاوز اعيش", "مش عايزه اعيش",
    "لا اريد ان اعيش", "لا اريد العيش", "مفيش سبب اعيش", "جرعه زائده",
]

# All phrases, normalized once when the app starts.
CRISIS_PHRASES = tuple(sorted({normalize(p) for p in _EN + _AR}))


def keyword_risk_check(text: str) -> bool:
    """True if the message contains any crisis phrase."""
    t = normalize(text)
    # Simple "contains" check: any phrase anywhere in the message is a hit.
    return any(p in t for p in CRISIS_PHRASES)
