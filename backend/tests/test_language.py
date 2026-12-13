import pytest

from app import compressor, language, router, services


@pytest.mark.parametrize("text, code", [
    ("Please summarize the following report and keep every number exactly as it is.", "en"),
    ("Hola, ¿podrías resumir el siguiente informe? Es muy importante que no cambies los números.", "es"),
    ("Bonjour, pourriez-vous résumer le rapport suivant ? Il est très important de ne pas changer les chiffres.", "fr"),
    ("Hallo, könntest du den folgenden Bericht zusammenfassen? Es ist sehr wichtig, dass du die Zahlen nicht änderst.", "de"),
    ("Olá, você pode resumir o relatório? Não mude os números, isso é muito importante para mim.", "pt"),
    ("Ciao, puoi riassumere il rapporto? Non cambiare i numeri, è molto importante per me.", "it"),
    ("नमस्ते, कृपया निम्नलिखित रिपोर्ट का सारांश दें। यह बहुत महत्वपूर्ण है।", "hi"),
    ("Bhai is report ka summary bana do, numbers change mat karna, kuch bhi nahi badalna hai.", "hi-Latn"),
    ("请总结以下报告，不要更改任何数字。这非常重要。", "zh"),
    ("以下のレポートを要約してください。数字は変更しないでください。", "ja"),
    ("Пожалуйста, кратко изложите следующий отчёт и не меняйте цифры.", "ru"),
    ("ok", "en"),
])
def test_detect(text, code):
    assert language.detect(text) == code


@pytest.mark.parametrize("text, expected", [
    # the "I was wondering help me" bug: the whole lead-in goes, and the sentence still reads
    ("I was wondering if you could please help me out with something.", "Help me out with something."),
    ("I'm wondering whether you could review this function.", "Review this function."),
    ("Please kindly summarize the report in order to save time.", "Summarize the report to save time."),
    # other languages: politeness words only
    ("Hola, ¿podrías por favor resumir el informe? Por favor, no inventes datos. Gracias de antemano.",
     "Hola, ¿podrías resumir el informe? No inventes datos."),
    ("Pourriez-vous s'il vous plaît résumer le rapport suivant ? Merci d'avance.",
     "Pourriez-vous résumer le rapport suivant ?"),  # French keeps its space before "?"
    ("Könntest du bitte den Bericht zusammenfassen? Bitte ändere nichts. Ich habe eine Bitte an dich. Danke im Voraus.",
     "Könntest du den Bericht zusammenfassen? Ändere nichts. Ich habe eine Bitte an dich."),  # the noun stays
    ("Olá, você pode por favor resumir o relatório? Não mude os números, por favor.",
     "Olá, você pode resumir o relatório? Não mude os números."),
    ("Ciao, puoi per favore riassumere il rapporto? Non cambiare i numeri, per me è importante.",
     "Ciao, puoi riassumere il rapporto? Non cambiare i numeri, per me è importante."),
    ("नमस्ते, कृपया निम्नलिखित रिपोर्ट का सारांश दें। संख्याएँ न बदलें। अग्रिम धन्यवाद।",
     "नमस्ते, निम्नलिखित रिपोर्ट का सारांश दें। संख्याएँ न बदलें।"),
])
def test_filler_rules(text, expected):
    assert compressor.compress(text)["compressed"] == expected


def test_spanish_words_are_not_stripped_from_english():
    text = "Write a Spanish lesson that teaches the phrase por favor to beginners, with five examples."
    assert compressor.compress(text)["compressed"] == text


def test_auto_keeps_english_only_pruning_away_from_other_languages(monkeypatch):
    monkeypatch.setattr(router, "choose", lambda *a, **k: {"method": "lm", "reason": "ordinary prompt"})
    tried = []
    monkeypatch.setattr(services.lm_pruner, "prune", lambda *a, **k: tried.append(a) or pytest.fail("pruned"))
    text = "Hola, ¿podrías por favor resumir el siguiente informe? Es muy importante que no cambies los números."
    result = services.compress_prompt(text, tokenizer_ids=["gpt-4o"], method="auto")
    assert result["auto"]["language"] == "es" and result["auto"]["route"] == "rules"
    assert "Spanish" in result["auto"]["reason"] and "por favor" not in result["compressed"]
    assert not tried


def test_untested_language_warning_for_explicit_word_pruning(monkeypatch):
    monkeypatch.setattr(services.lm_pruner, "prune", lambda text, *a, **k: compressor.compress(text))
    text = "Hallo, könntest du bitte den folgenden Bericht zusammenfassen? Es ist sehr wichtig, dass du die Zahlen nicht änderst."
    try:
        result = services.compress_prompt(text, tokenizer_ids=["gpt-4o"], method="lm")
    except services.ServiceDependencyError:
        pytest.skip("explicit word pruning needs the ML packages")
    assert "untested_language" in [w["code"] for w in result["warnings"]]
