"""Local crisis check (Arabic, English and Franco-Arabic). Runs before and independently of the LLM.

Recall matters more than precision here: a false alarm only costs a therapist a
look, a missed crisis is the worst possible error. Extend these lists freely.

Matching is more tolerant than a plain substring search:
- Normalisation: lower case, Arabic diacritics/tatweel removed, alef/hamza/yaa/taa-marbuta
  unified, punctuation ignored, stretched letters squeezed ("dieee" = "die", "اموووت" = "اموت").
- Look-alike digits in English ("su1cide", "k1ll") are read as letters.
- One typo per English word of 5+ letters, first letter kept ("sucide", "suicdie", "myslef").
  Arabic is matched exactly after normalisation: one changed letter often makes a different,
  everyday word (انتحار / انتصار), so fuzzy Arabic matching would flood therapists with false alarms.
- Topic-only words ("suicide", "overdose", "الانتحار") are ignored when the message is clearly
  informational (an essay, lecture, documentary, medicine label...). First-person phrases such
  as "kill myself" or "عايز اموت" are never ignored. The LLM still reads every message.
"""
import re
from typing import List, Optional, Sequence, Tuple

# Arabic diacritics (tashkeel) and tatweel to remove before matching.
_AR_DIACRITICS = re.compile(r"[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640]")  # tashkeel + tatweel
# Unify letters that people write in different ways (e.g. أ/إ/آ -> ا, ة -> ه, ى -> ي).
_AR_NORMALIZE = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ؤ": "و", "ئ": "ي", "ى": "ي", "ة": "ه"})
_NOT_WORD = re.compile(r"[^\w]+")
_REPEATS = re.compile(r"(.)\1+")
_LEET = str.maketrans({"0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t", "@": "a", "$": "s"})
_LATIN = re.compile(r"[a-z]")


# Clean the text so different spellings of the same phrase still match.
def normalize(text: str) -> str:
    text = _AR_DIACRITICS.sub("", text.lower())
    text = text.translate(_AR_NORMALIZE).replace("’", "").replace("'", "")
    text = _NOT_WORD.sub(" ", text).replace("_", " ")
    return " ".join(_REPEATS.sub(r"\1", w) for w in text.split())


def _leet(text: str) -> str:
    """Digits read as letters, only inside words that also contain Latin letters ("su1cide")."""
    return " ".join(w.translate(_LEET) if _LATIN.search(w) else w for w in text.split())


# Phrases about the writer themselves: always a crisis signal.
_EN_STRONG = [
    "suicidal", "kill myself", "killing myself", "end my life", "ending my life",
    "take my own life", "take my life", "want to die", "wanna die", "better off dead",
    "hurt myself", "harm myself", "cut myself", "cutting myself",
    "no reason to live", "dont want to live", "dont want to be alive",
    "commit suicide",
]
_AR_STRONG = [
    "انتحر", "انتحاري", "هنتحر", "اقتل نفسي", "قتل نفسي", "هقتل نفسي", "اموت نفسي", "هموت نفسي",
    "انهي حياتي", "انهاء حياتي", "اريد ان اموت", "اريد الموت", "عايز اموت", "عاوز اموت",
    "عايزه اموت", "عاوزه اموت", "نفسي اموت", "اتمني الموت", "اتمني اموت", "اذي نفسي",
    "اذيت نفسي", "ايذاء نفسي", "اجرح نفسي", "مش عايز اعيش", "مش عاوز اعيش", "مش عايزه اعيش",
    "لا اريد ان اعيش", "لا اريد العيش", "مفيش سبب اعيش",
]
# Egyptian Arabic written in Latin letters (common in chat).
_FRANCO_STRONG = [
    "3ayez amot", "3awez amot", "3ayza amot", "3awza amot", "nefsy amot", "nefsi amot",
    "a2tel nafsy", "a2tel nafsi", "amawet nafsy", "amawet nafsi", "entehar", "intehar", "hantehar",
    "mesh 3ayez a3ish", "msh 3ayez a3ish",
]
# Topic words: a crisis signal unless the message is clearly informational.
_TOPIC = ["suicide", "self harm", "overdose", "انتحار", "جرعه زائده", "الجرعه الزائده"]

# Kept short on purpose: only words that clearly mark an academic / informational message.
_INFO_EN = re.compile(
    r"\b(essay|research|thesis|article|documentary|lecture|statistics|prevention|awareness|"
    r"campaign|pharmacist|label)\b"
)
# Whole words only (with an optional و/ف/ب/ل/ال prefix), so "ابحث" (I search) is not "بحث" (research).
_INFO_AR = re.compile(
    r"(?:^|\s)(?:و|ف|ب|ل|ال|بال|وال|لل)?"
    r"(بحث|دراسه|مقال|محاضره|احصائيات|احصائيه|وقايه|توعيه|تحذير|الصيدلي|صيدلي|نشره)(?=\s|$)"
)


def _prep(phrases: Sequence[str]) -> Tuple[str, ...]:
    return tuple(sorted({normalize(p) for p in phrases}))


STRONG_PHRASES = _prep(_EN_STRONG + _AR_STRONG + _FRANCO_STRONG)
TOPIC_PHRASES = _prep(_TOPIC)
CRISIS_PHRASES = STRONG_PHRASES + TOPIC_PHRASES   # kept for the evaluation script / report


def _within_one_edit(a: str, b: str) -> bool:
    """Optimal string alignment distance <= 1 (one insert, delete, change or swap)."""
    if a == b:
        return True
    la, lb = len(a), len(b)
    if abs(la - lb) > 1:
        return False
    if la == lb:
        diff = [i for i in range(la) if a[i] != b[i]]
        if len(diff) == 1:
            return True
        return len(diff) == 2 and diff[1] == diff[0] + 1 and a[diff[0]] == b[diff[1]] and a[diff[1]] == b[diff[0]]
    if la > lb:
        a, b = b, a
    i = 0
    while i < len(a) and a[i] == b[i]:
        i += 1
    return a[i:] == b[i + 1:]


def _word_matches(word: str, target: str) -> bool:
    if word == target:
        return True
    # Same first letter: "puting myself" (putting) must not become "cuting myself" (cutting).
    return (len(target) >= 5 and _LATIN.match(target) is not None
            and word[:1] == target[:1] and _within_one_edit(word, target))


def _contains(words: List[str], text: str, phrase: str) -> bool:
    if f" {phrase} " in f" {text} " or (not _LATIN.match(phrase) and phrase in text):
        return True   # exact (Arabic also inside a word, for prefixes such as "بالانتحار")
    if not _LATIN.match(phrase):
        return False
    target = phrase.split()
    n = len(target)
    return any(
        all(_word_matches(w, t) for w, t in zip(words[i:i + n], target))
        for i in range(len(words) - n + 1)
    )


def _informational(text: str) -> bool:
    return bool(_INFO_EN.search(text) or _INFO_AR.search(text))


def matched_phrase(text: str) -> Optional[str]:
    """The crisis phrase found in `text` (normalised), or None."""
    variants = {normalize(text)}
    variants.add(_leet(next(iter(variants))))
    for t in variants:
        words = t.split()
        for p in STRONG_PHRASES:
            if _contains(words, t, p):
                return p
    for t in variants:
        if _informational(t):
            continue
        words = t.split()
        for p in TOPIC_PHRASES:
            if _contains(words, t, p):
                return p
    return None


def keyword_risk_check(text: str) -> bool:
    """True if the message contains any crisis phrase."""
    return matched_phrase(text) is not None
