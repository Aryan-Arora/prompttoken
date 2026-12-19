// Recorded with rule-based cleanup and the GPT-4o tokenizer. The hero, receipt
// and editor share this input so the example can be reproduced without ML.
const parts = [
  { text: "I was wondering if you could please ", removed: true },
  { text: "review this pull request " },
  { text: "in order ", removed: true },
  { text: "to find race conditions. " },
  { text: "Please ", removed: true },
  { text: "suggest a minimal fix. Keep the public API unchanged." },
  { text: " Thanks in advance!", removed: true },
];

export const promptExample = {
  id: "prompt",
  label: "Code review prompt",
  method: "rules",
  parts,
  text: parts.map(part => part.text).join(""),
  compressed: "Review this pull request to find race conditions. Suggest a minimal fix. Keep the public API unchanged.",
  before: 34,
  after: 20,
};
