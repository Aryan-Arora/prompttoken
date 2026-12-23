# Other languages

## What ships now (2026-12-13)

- **Language detection** (`backend/app/language.py`): writing system first (Devanagari, Chinese,
  Japanese, Korean, Arabic, Cyrillic, …), then common words for Latin-script languages (English,
  Spanish, French, German, Portuguese, Italian, and Hindi/Hinglish in Latin letters). Short or unclear
  text counts as English, which keeps the old behaviour. The detected code is in every Auto reply
  (`auto.language`).
- **Politeness words removed in Spanish, Portuguese, French, Italian, German and Hindi**: the
  equivalents of "please" and a sentence that is only "thanks in advance", the same kind of words as
  English rules that passed their tests. They apply only to text detected as that language. German
  "Bitte" as a noun is kept, and French keeps its space before "?".
- **Safety:** Auto never applies word pruning to non-English text, because LLMLingua-2 pruning passed
  its instruction-following test on English only. Choosing a word-pruning method yourself on
  non-English text shows an `untested_language` warning.
- Logs are compacted the same way in every language (that works on line shapes, not words), and
  question-based sentence selection works on word overlap in any language.
- Fixed in the same change: "I was wondering if you could please help me" now becomes "Help me"
  instead of "I was wondering help me".

Check: none of the 541 IFEval prompts compress differently because of this change, and all 541 are
detected as English, so the published English evidence still holds.

## What savings to expect

Small: a few percent on polite prompts, nothing on prompts without politeness words. Repeated
sentences are removed in any language. Real savings on typed non-English prompts need word pruning
that passes a test in that language.

## Plan for real non-English compression (the big job)

1. **Data:** a multilingual instruction-following set with code-checked instructions, such as a
   translated IFEval (e.g. Multi-IF or M-IFEval), in Spanish, French, German, Portuguese, Hindi, and
   Hinglish from real users if available. Split into a development half and a held-out half, as for English.
2. **Candidates:** LLMLingua-2 multilingual (already the model we use; its base is multilingual BERT,
   but it was trained on English labels) at light, and the rule set above.
3. **Pass mark, written before the run:** per language, retained >= 0.95 with the paired-bootstrap
   95% lower bound >= 0.90, and at least 5% saved, the same mark as English.
4. **Ship per language:** each language that passes gets word pruning in Auto; the others keep
   rules. Results go in `docs/evidence.md` whatever they show.

Cost: the local answer model runs free; a frontier answer model costs a few dollars per language
(see `docs/frontier-eval.md`).
