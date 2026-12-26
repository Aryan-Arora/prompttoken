"""Words, sizes and stop words for text that is not in Latin letters (Hindi, Chinese and others).

lm_pruner.select_sentences matches a question to sentences by shared words. Its English word finder
only sees a-z and 0-9, so for Hindi or Chinese it matched nothing but numbers and Latin names. This
module finds the words in those scripts:

* Scripts that put spaces between words: a word is letters plus their combining marks, so a Hindi
  vowel sign never splits a word. A few common endings are stripped, as the English path does.
* Chinese has no spaces: pairs of neighbouring characters stand in for words.

A script is in MATCHED only if it passed the test in docs/evidence.md ("Hindi, Chinese and other
scripts"). For anything else the question route leaves the text as it is: Japanese, Tamil and Urdu were
measured and missed the mark, and Korean, Hebrew and Thai were not measured.
"""
import re
import unicodedata

BLOCKS = {
    "devanagari": "\u0900-\u097f", "bengali": "\u0980-\u09ff", "gurmukhi": "\u0a00-\u0a7f",
    "gujarati": "\u0a80-\u0aff", "odia": "\u0b00-\u0b7f", "tamil": "\u0b80-\u0bff", "telugu": "\u0c00-\u0c7f",
    "kannada": "\u0c80-\u0cff", "malayalam": "\u0d00-\u0d7f",
    "cjk": "\u3005\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff",
    "hangul": "\u1100-\u11ff\uac00-\ud7a3", "arabic": "\u0600-\u06ff", "cyrillic": "\u0400-\u04ff",
    "greek": "\u0370-\u03ff", "hebrew": "\u0590-\u05ff", "thai": "\u0e00-\u0e7f",
}
MATCHED = {"devanagari", "bengali", "gurmukhi", "gujarati", "odia", "telugu", "kannada", "malayalam",
           "cjk", "arabic", "cyrillic", "greek"}
MAIN_SHARE = 0.3  # the same share language.detect uses

_BLOCK = {name: re.compile(f"[{chars}]") for name, chars in BLOCKS.items()}
_ANY = re.compile("[" + "".join(BLOCKS.values()) + "]")
_KANA = re.compile(r"[\u3041-\u30fa]")
_URDU = re.compile(r"[\u0679\u0688\u0691\u06ba\u06d2]")  # letters Urdu adds to the Arabic script
_LETTER = re.compile(r"[^\W\d_]")
_ASCII = re.compile(r"[a-z0-9]+")
_CJK_CHAR = re.compile(f"[{BLOCKS['cjk']}]")
_KATAKANA = re.compile(r"[\u30a1-\u30fa\u30fc]{2,}")
_HAN = re.compile(r"[\u3005\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]+")
# Letters and digits, combining marks, and the joiners used inside Indic words.
_WORD = re.compile(r"(?:[^\W_]|[\u0300-\u036f\u0483-\u0489\u0591-\u05c7\u0610-\u061a\u064b-\u065f\u0670"
                   r"\u0900-\u0903\u093a-\u094f\u0951-\u0957\u0962\u0963\u0980-\u0983\u09bc-\u09d7\u09e2\u09e3"
                   r"\u0a01-\u0a03\u0a3c-\u0a51\u0a70\u0a71\u0a81-\u0a83\u0abc-\u0acd\u0ae2\u0ae3"
                   r"\u0b01-\u0b03\u0b3c-\u0b57\u0b62\u0b63\u0b82\u0bbe-\u0bd7\u0c00-\u0c04\u0c3c-\u0c56\u0c62\u0c63"
                   r"\u0c81-\u0c83\u0cbc-\u0cd6\u0ce2\u0ce3\u0d00-\u0d03\u0d3b-\u0d57\u0d62\u0d63\u200c\u200d])+")
_DROP = re.compile("[\u200c\u200d\u093c\u09bc\u0a3c\u0abc\u0b3c\u0cbc\u0640\u0610-\u061a\u064b-\u065f\u0670\u0300-\u036f]")

# Grammar words and question words, as in the English list. Languages without a list rely on the
# rarity weight, which already gives words found in most sentences almost none.
_STOP = set((
    "का की के को से में मे पर और या है हैं था थी थे हो होता होती होते हुआ हुई हुए ने यह वह ये वे इस उस इन उन इसके उसके "
    "इसकी उसकी इसका उसका कि जो जिस एक भी ही तो तक लिए साथ कर करने करता करती करते किया किए गया गई गए द्वारा रूप "
    "क्या कौन कौनसा कौनसी किस किसने किसे किसका किसकी किसके कब कहा कहां कैसे क्यों कितना कितनी कितने नहीं "
    "आहे आहेत होते होता होती आणि किंवा च्या चा ची चे ला ने हे हा ही तो ती ते काय कोण कोणत्या कोणती कोणता केव्हा कुठे कसे किती "
    "এবং ও বা এর এই সেই যে কি কী কে কোন কত কখন কোথায় কেন কিভাবে কীভাবে হয় ছিল হয়েছিল করে করা জন্য থেকে একটি "
    "и в во на с со к ко по за из от до о об у а но или не что это как который которая которые какой какая какие "
    "какое кто где когда почему сколько был была были было для его ее их "
    "في من على إلى عن مع هو هي ما ماذا متى أين كيف كم لماذا التي الذي هذا هذه كان كانت أو و أن الى أي "
    "και το τα η ο οι των του της τη την τον σε με για από που είναι ήταν τι ποιος ποια ποιο πότε πού πώς πόσο πόσα "
).split())
_CJK_STOP = re.compile(
    "什么|甚麼|什麼|哪[些个個里裡]?|谁|誰|多少|几|幾|怎[么麼样樣]?|为何|為何|为什么|如何|是否|多[长長大高远遠久]|[的了是在和与與及或之其这這那个個有被把就都也而吗嗎呢]"
    "|何[時年月日人歳]?|誰|幾")

_ENDINGS = {
    "devanagari": ("ियों", "ियां", "ाओं", "ाएं", "ुओं", "ुएं", "ाने", "ाना", "ाती", "ाता", "ाते",
                   "ों", "ें", "ीं", "ां", "ता", "ती", "ते", "ना", "नी", "ने", "ा", "ी", "ि", "े", "ो", "ू", "ु"),
}
MIN_STEM = 2
PREFIX = {"tamil": 5, "telugu": 5, "kannada": 5, "malayalam": 5, "bengali": 5, "gujarati": 5, "gurmukhi": 5,
          "odia": 5, "cyrillic": 5, "greek": 5}


def main_script(text):
    """The script most of `text` is written in, or "" when that is Latin (or there are no letters).
    "cjk" is Chinese; Japanese and Urdu share a script with another language and get their own name."""
    if not _ANY.search(text):
        return ""
    letters = len(_LETTER.findall(text)) or 1
    name, most = max(((n, len(rx.findall(text))) for n, rx in _BLOCK.items()), key=lambda item: item[1])
    if most / letters < MAIN_SHARE:
        return ""
    if name == "cjk" and len(_KANA.findall(text)) > 0.1 * most:
        return "japanese"
    return "urdu" if name == "arabic" and _URDU.search(text) else name


def has_script(text, name):
    return bool(_BLOCK[name].search(text))


def other_words(text):
    """The words of `text` that are not in Latin letters, in order. () for ordinary English."""
    return tuple(w for w in _WORD.findall(text) if _ANY.search(w)) if _ANY.search(text) else ()


def size(text):
    """How long a sentence is, in words. A Chinese or Japanese character counts as one word."""
    characters = len(_CJK_CHAR.findall(text))
    return characters + len(_CJK_CHAR.sub(" ", text).split()) if characters else len(text.split())


def _normal(word):
    form = "NFC" if _BLOCK["hangul"].search(word) else "NFD"  # NFD splits accents and nuktas off, but also Hangul
    word = _DROP.sub("", unicodedata.normalize(form, word)).replace("\u0901", "\u0902")
    return "".join(str(unicodedata.digit(c)) if c.isdigit() else c for c in word)


def _shorten(word, script):
    for ending in _ENDINGS.get(script, ()):
        if word.endswith(ending) and len(word) - len(ending) >= MIN_STEM:
            return word[:-len(ending)]
    keep = PREFIX.get(script, 0)
    return word[:keep] if keep and len(word) > keep else word


def terms(text, script):
    """The set of words of `text` used for matching."""
    text = unicodedata.normalize("NFKC", text).lower()
    if script in ("cjk", "japanese"):
        out = set(_ASCII.findall(text)) | set(_KATAKANA.findall(text))
        for run in _HAN.findall(_CJK_STOP.sub(" ", text)):
            out.update(run[i:i + 2] for i in range(len(run) - 1))
        return out
    out = set()
    for word in _WORD.findall(text):
        plain = _normal(word)
        if word in _STOP or plain in _NORMAL_STOP or not plain:
            continue
        out.add(_shorten(plain, script) if _ANY.search(word) else plain)
    return out


_NORMAL_STOP = {_normal(w) for w in _STOP}
