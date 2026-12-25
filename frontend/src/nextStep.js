// What to suggest after a compression that saved little, so a first try does not end at "0%".
const LONG = 1500; // characters; below this there is too little for a question to cut
const LITTLE = 10; // percent of tokens saved
// Languages where keeping only the relevant sentences was seen to work (docs/evidence.md 6n for the
// ones after hi-Latn). In others, Japanese and Tamil for example, a question changes nothing.
const SENTENCES_WORK = ["en", "es", "fr", "de", "pt", "it", "hi-Latn",
  "hi", "zh", "ar", "ru", "el", "bn", "pa", "gu", "or", "te", "kn", "ml"];

// "question": ask what the document is for. "sample": show where the savings are. "": nothing to add.
export function nextStep(text, result) {
  const auto = result?.auto;
  if (!auto || !["rules", "lm", "skip"].includes(auto.route)) return "";
  const language = auto.language || "en";
  const long = language === "zh" ? LONG / 2 : LONG; // Chinese says as much in half the characters
  if (auto.route === "rules" && text.length > long && SENTENCES_WORK.includes(language)) return "question";
  const count = result.tokens?.["gpt-4o"] || Object.values(result.tokens || {})[0];
  return language !== "en" || !count || count.saved_pct < LITTLE ? "sample" : "";
}

// One sentence on the counted check, or "" when the text was not treated as a log.
export function errorCheckText(result) {
  const check = result?.error_check;
  if (!check) return "";
  if (!check.found) return "No line in this log mentions a warning or an error.";
  if (check.kept < check.found) {
    const gone = check.found - check.kept;
    return `${gone.toLocaleString("en-US")} of ${check.found.toLocaleString("en-US")} different warnings and errors ${gone === 1 ? "is" : "are"} not in the output.`;
  }
  return check.found === 1 ? "The one warning or error in this log is in the output."
    : `${check.kept.toLocaleString("en-US")} of ${check.found.toLocaleString("en-US")} different warnings and errors are in the output.`;
}
