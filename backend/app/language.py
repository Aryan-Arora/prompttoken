"""Which language a prompt is in, cheaply: writing system first, then common words for Latin scripts.

Used to pick filler rules for that language, and to keep methods that were only tested on English
(LLMLingua-2 word pruning) away from other languages until they pass a test there.

Codes: en, es, fr, de, pt, it, hi (Devanagari), hi-Latn (Hindi or Hinglish in Latin letters), zh, ja,
ko, ar, ru, other. Short or unclear text counts as "en", which keeps today's behaviour.
"""
import re

SCRIPTS = [  # (code, regex of the script's letters)
    ("hi", r"[ऀ-ॿ]"),
    ("ja", r"[぀-ヿ]"),
    ("ko", r"[가-힯ᄀ-ᇿ]"),
    ("zh", r"[一-鿿]"),
    ("ar", r"[؀-ۿ]"),
    ("ru", r"[Ѐ-ӿ]"),
    ("other", r"[฀-๿ঀ-৿਀-੿઀-૿଀-୿஀-௿ఀ-౿ಀ-೿ഀ-ൿ֐-׿Ͱ-Ͽ]"),
]
_SCRIPTS = [(code, re.compile(rx)) for code, rx in SCRIPTS]
_LETTER = re.compile(r"[^\W\d_]", re.UNICODE)
_WORD = re.compile(r"[^\W\d_]+(?:'[^\W\d_]+)?", re.UNICODE)

COMMON = {
    "en": {"the", "and", "is", "are", "you", "to", "of", "a", "in", "that", "it", "with", "for", "this",
           "please", "what", "be", "on", "i", "my", "your", "can", "will", "not", "have"},
    "es": {"el", "la", "los", "las", "de", "que", "y", "en", "un", "una", "por", "para", "es", "con",
           "no", "se", "del", "lo", "como", "pero", "más", "su", "favor", "qué", "está"},
    "fr": {"le", "la", "les", "de", "des", "et", "est", "un", "une", "que", "pour", "dans", "vous", "pas",
           "du", "il", "ce", "qui", "sur", "avec", "au", "ne", "plaît", "je", "mon"},
    "de": {"der", "die", "das", "und", "ist", "nicht", "ein", "eine", "zu", "den", "mit", "sich", "du",
           "im", "dem", "ich", "sie", "es", "auf", "für", "bitte", "wie", "auch", "dass", "von"},
    "pt": {"o", "os", "as", "de", "que", "e", "é", "um", "uma", "para", "com", "não", "do", "da", "em",
           "você", "por", "favor", "isso", "mais", "seu", "sua", "como", "mas", "ao"},
    "it": {"il", "lo", "gli", "le", "di", "che", "e", "è", "un", "una", "per", "con", "non", "del",
           "della", "sono", "questo", "come", "ma", "si", "piacere", "favore", "mi", "ti", "anche"},
    "hi-Latn": {"hai", "ka", "ki", "ke", "ko", "mat", "karo", "karna", "kya", "nahi", "nahin", "bhai",
                "mein", "aur", "bhi", "kar", "do", "yeh", "woh", "hain", "tha", "kuch", "kaise", "batao"},
}


def detect(text: str) -> str:
    letters = _LETTER.findall(text[:5000])
    if len(letters) < 12:
        return "en"
    counts = {code: len(rx.findall(text[:5000])) for code, rx in _SCRIPTS}
    code, best = max(counts.items(), key=lambda item: item[1])
    if best / len(letters) >= 0.3:
        if code == "zh" and counts["ja"]:
            return "ja"  # Japanese mixes kanji with kana
        return code
    words = [w.lower() for w in _WORD.findall(text[:5000])]
    if len(words) < 4:
        return "en"
    scores = {lang: sum(w in common for w in words) for lang, common in COMMON.items()}
    # Spanish and Portuguese share many words; the accented ones and "você"/"não" separate them.
    lang, top = max(scores.items(), key=lambda item: item[1])
    if top < max(2, 0.12 * len(words)) or (lang != "en" and top <= scores["en"]):
        return "en"
    return lang
