// Saved tokens as room in a usage limit: a text half as long leaves room for the same amount again.
// It describes this text only. Plans do not publish limits in tokens, so never turn it into messages.
export function extraRoom(before, after) {
  if (!(after > 0 && before > after)) return "";
  const percent = Math.round(100 * (before / after - 1));
  return percent ? `about ${percent.toLocaleString("en-US")}% more room` : "";
}
