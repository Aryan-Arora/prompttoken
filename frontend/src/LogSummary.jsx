// The routine lines around each warning or error, counted in the original and in
// the recorded result. Markers such as "[5 similar lines omitted]" are not log lines.
const alertLine = /^(.* (?:WARN|ERROR) .*)$/m;
const countLines = text => text.split("\n").filter(line => line && !line.startsWith("[")).length;

export default function LogSummary({ text, sample }) {
  const kept = sample.compressed.split(alertLine);
  const saved = 100 * (1 - sample.after / sample.before);
  return (
    <div className="log-summary">
      <p className="log-total">
        <strong>{sample.after.toLocaleString()} tokens</strong>
        <span>down from {sample.before.toLocaleString()}</span>
        <b>{saved.toFixed(1)}% saved</b>
      </p>
      <ul>
        {text.split(alertLine).map((part, i) => i % 2 ? (
          <li key={i} className="log-alert"><code>{part}</code><span>Kept</span></li>
        ) : (
          <li key={i}>{countLines(part)} routine lines<span>{countLines(kept[i])} kept</span></li>
        ))}
      </ul>
    </div>
  );
}
