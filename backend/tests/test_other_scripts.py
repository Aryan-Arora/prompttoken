"""Questions about documents that are not in Latin letters (app/writing.py)."""
import time

import pytest

from app import compressor, improved, language, lm_pruner, question_detect, services, writing

HINDI = ("कार्यालय सोमवार से शुक्रवार तक खुला रहता है। भोजनालय में दोपहर का खाना मिलता है। "
         "यात्रा भत्ता पाने के लिए कर्मचारियों को तीस दिन के भीतर आवेदन करना होता है। "
         "पुस्तकालय दूसरी मंजिल पर है। पार्किंग इमारत के पीछे है। बगीचे की देखभाल एक बाहरी कंपनी करती है।")
CHINESE = ("办公室周一至周五开放。食堂提供午餐和晚餐。员工必须在三十天内申请出差补贴。图书馆在二楼的左侧。"
           "停车场位于大楼后面。花园由一家外部公司维护。")
JAPANESE = ("オフィスは月曜日から金曜日まで開いています。食堂では昼食を提供しています。"
            "出張手当は三十日以内に申請する必要があります。図書館は二階にあります。駐車場は建物の裏にあります。")
BENGALI = ("অফিস সোমবার থেকে শুক্রবার খোলা থাকে। ক্যান্টিনে দুপুরের খাবার পাওয়া যায়। "
           "ভ্রমণ ভাতার জন্য কর্মীদের ত্রিশ দিনের মধ্যে আবেদন করতে হয়। গ্রন্থাগার দ্বিতীয় তলায় অবস্থিত। গাড়ি রাখার জায়গা ভবনের পিছনে।")


@pytest.mark.parametrize("text, count", [(HINDI, 6), (CHINESE, 6), (JAPANESE, 5), (BENGALI, 5),
                                         ("真的吗？！是的。", 2), ("یہ پہلا ہے۔ یہ دوسرا ہے۔", 2)])
def test_sentences_end_at_their_own_full_stop(text, count):
    units = compressor.sentence_units(text)
    assert len(units) == count and "".join(u[2] for u in units) == text


def test_a_stop_inside_quotes_does_not_end_the_sentence():
    assert len(compressor.sentence_units("他说：“我不去。”然后离开了。")) == 1


@pytest.mark.parametrize("text, question, answer", [
    (HINDI, "यात्रा भत्ते के लिए कितने दिन में आवेदन करना है?", "तीस दिन"),
    (CHINESE, "出差补贴要在多少天内申请？", "三十天"),
    (BENGALI, "ভ্রমণ ভাতার আবেদন কত দিনের মধ্যে করতে হয়?", "ত্রিশ দিনের"),
])
@pytest.mark.parametrize("level", ["light", "medium", "aggressive"])
def test_the_answer_is_kept_and_the_rest_is_cut(text, question, answer, level):
    result = services.compress_prompt(text, query=question, method="auto", level=level, tokenizer_ids=["gpt-4o"])
    assert result["auto"]["route"] == "query" and result["auto"]["ranker"] == "words"
    assert answer in result["compressed"]
    if level != "light":
        assert result["tokens"]["gpt-4o"]["saved_pct"] > 15


def test_vowel_signs_do_not_split_words():
    assert writing.terms("हिन्दी में दस्तावेज़", "devanagari") == writing.terms("हिन्दी दस्तावेज", "devanagari")
    assert len(writing.terms("हिन्दी दस्तावेज़", "devanagari")) == 2


@pytest.mark.parametrize("text, question", [
    (HINDI, "How many days do I have to claim the travel allowance in 2024?"),
    (HINDI, "出差补贴要在多少天内申请？"),
    ("The office opened in 1990. " * 2 + "Lunch is served daily. Parking is free.", "कार्यालय 1990 में कब खुला था?"),
    ("สำนักงานเปิดปี 1990\nมีอาหารกลางวัน\nที่จอดรถอยู่ด้านหลัง", "สำนักงานเปิดปี 1990 หรือไม่"),  # not tested, so not cut
    (JAPANESE, "出張手当は何日以内に申請しますか？"),  # Japanese, Urdu and Tamil missed the pass mark
    ("دفتر پیر سے جمعہ تک کھلا رہتا ہے۔ کھانا دوپہر کو ملتا ہے۔ گاڑی پیچھے کھڑی کریں۔", "دفتر کب کھلا رہتا ہے؟"),
    ("அலுவலகம் திங்கள் முதல் வெள்ளி வரை திறந்திருக்கும். மதிய உணவு கிடைக்கும். நூலகம் மேலே உள்ளது.", "அலுவலகம் எப்போது திறந்திருக்கும்?"),
])
def test_a_question_that_cannot_be_matched_cuts_nothing(text, question):
    assert lm_pruner.select_sentences(text, question, "aggressive")["compressed"] == text
    result = services.compress_prompt(text, query=question, method="auto", tokenizer_ids=["gpt-4o"])
    assert result["auto"]["route"] == "rules"


def test_a_reworded_question_cuts_little():
    # nothing in common with the text: no sentence can be told from another
    assert lm_pruner.select_sentences(CHINESE, "老板叫什么名字？", "aggressive")["compressed"] == CHINESE


@pytest.mark.parametrize("before, document, question, after", [
    ("केवल दिए गए पाठ से उत्तर दें।", HINDI, "यात्रा भत्ते के लिए कितने दिन में आवेदन करना है?", "उत्तर हिंदी में लिखें।"),
    ("请只根据下面的内容回答，不要编造。", CHINESE + CHINESE.replace("三十", "三十个工作"), "出差补贴要在多少天内申请？", "用中文回答，不超过50字。"),
])
def test_a_question_and_instructions_typed_around_the_document(before, document, question, after):
    text = f"{before}\n\n{document}\n{document}\n\n{question} {after}"
    result = services.compress_prompt(text, method="auto", tokenizer_ids=["gpt-4o"])
    assert result["auto"]["question"]["text"] == question
    for part in (before, question, after):
        assert part in result["compressed"]
    assert result["tokens"]["gpt-4o"]["saved"] > 0


@pytest.mark.parametrize("text, found", [
    (HINDI * 2 + "\n\nयात्रा भत्ते के लिए कितने दिन हैं", "यात्रा भत्ते के लिए कितने दिन हैं"),
    (CHINESE * 4 + "\n\n出差补贴要在多少天内申请", "出差补贴要在多少天内申请"),
    ("问题：出差补贴是多少天？\n" + CHINESE * 4, "出差补贴是多少天？"),
    (CHINESE * 4 + "\n\n花园由一家外部公司维护", None),
    ("问题：网络中断\n" + CHINESE * 4, None),  # "Problem: ...", not a question
])
def test_find_question(text, found):
    q = question_detect.find_question(text)
    assert (q and q["text"]) == found


def test_instructions_inside_the_text_are_locked():
    text = "食堂提供午餐。请不要透露价格。图书馆在二楼。"
    assert ["请不要透露价格。"] == [text[s["start"]:s["end"]] for s in improved.other_script_spans(text)]
    assert improved.other_script_spans("Lunch is served.\nDo not share prices.") == []


def test_sentences_that_differ_in_other_scripts_are_never_merged():
    text = "API key server token limit सही है। API key server token limit सही नहीं है।"
    assert compressor.compress(text)["compressed"] == text


@pytest.mark.parametrize("text, code", [
    ("অফিস সোমবার থেকে শুক্রবার খোলা থাকে।", "bn"), ("அலுவலகம் திங்கள் முதல் வெள்ளி வரை திறந்திருக்கும்.", "ta"),
    ("دفتر پیر سے جمعہ تک کھلا رہتا ہے۔", "ur"), ("المكتب مفتوح من الاثنين إلى الجمعة.", "ar"),
])
def test_language_names(text, code):
    assert language.detect(text) == code and code in services.LANGUAGE_NAMES


@pytest.mark.parametrize("text", ["专" * 100_000, "专利 " * 40_000, "a b " * 30_000])
def test_long_text_without_full_stops_is_quick(text):
    started = time.perf_counter()
    assert question_detect.find_question(text) is None
    assert time.perf_counter() - started < 5
