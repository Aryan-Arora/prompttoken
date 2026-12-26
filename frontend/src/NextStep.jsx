import { useState } from "react";
import { nextStep } from "./nextStep.js";
import outputs from "./sampleOutputs.json";
import "./NextStep.css";

const { before, after } = outputs.logs;
const LANGUAGES = {
  es: "Spanish", fr: "French", de: "German", pt: "Portuguese", it: "Italian", hi: "Hindi", "hi-Latn": "Hinglish",
  zh: "Chinese", ja: "Japanese", ko: "Korean", ar: "Arabic", ru: "Russian", ur: "Urdu", bn: "Bengali",
  pa: "Punjabi", gu: "Gujarati", or: "Odia", ta: "Tamil", te: "Telugu", kn: "Kannada", ml: "Malayalam", el: "Greek",
};

// `ask` compresses the same text again around a question. `showSample` opens the sample log.
export default function NextStep({ text, result, ask, showSample, pending }) {
  const [question, setQuestion] = useState("");
  const step = nextStep(text, result);
  if (!step) return null;
  const language = LANGUAGES[result.auto.language];

  if (step === "question") {
    return (
      <form className="next-step" onSubmit={event => { event.preventDefault(); if (question.trim()) ask(question.trim()); }}>
        <label htmlFor="next-question">What do you want to know from this text?</label>
        <p>Without a question, a long document only gets light cleanup. With one, Toksnip keeps the sentences that share its words and removes the rest.{language && ` Ask in ${language}, like the text.`}</p>
        <div>
          <input id="next-question" type="text" maxLength={300} value={question} disabled={pending}
            placeholder="How long do I have to claim the allowance?" onChange={event => setQuestion(event.target.value)} />
          <button type="submit" className="button button-primary" disabled={pending || !question.trim()}>
            {pending ? "Compressing…" : "Compress around it"}
          </button>
        </div>
      </form>
    );
  }

  return (
    <div className="next-step">
      <strong>See what a log saves</strong>
      <p>
        {language ? `This looks like ${language}. Toksnip only removes filler and repeats here, because cutting single words is only tested on English.`
          : "Short or already tidy text has little to cut."}
        {" "}Long, repetitive logs are different: our sample log goes from {before.toLocaleString("en-US")} to {after.toLocaleString("en-US")} tokens and keeps its warning and error.
      </p>
      <div><a className="button button-secondary" href="/log-compressor" onClick={showSample}>Show the sample log</a></div>
    </div>
  );
}
