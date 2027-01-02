import { useEffect, useMemo, useRef, useState } from "react";
import "./LogCut.css";

const SWEEP = 1100; // the blade crosses the page; LogCut.css closes the gaps after it
const END = 2100;

// Every line of the log as a row, with its place before and after the cut. Kept
// lines are matched against the recorded result. Its "[5 similar lines omitted]"
// markers are not log lines, so they have no row.
function layout(text, compressed) {
  const kept = compressed.split("\n").filter(line => !line.startsWith("["));
  const before = { bars: 0, keys: 0 };
  const after = { bars: 0, keys: 0 };
  let next = 0;
  const rows = text.split("\n").map(line => {
    const key = / (WARN|ERROR) /.test(line);
    const stays = line === kept[next];
    const style = { "--b0": before.bars, "--k0": before.keys, "--b1": after.bars, "--k1": after.keys };
    const count = key ? "keys" : "bars";
    before[count] += 1;
    if (stays) {
      after[count] += 1;
      next += 1;
    }
    return { line, key, stays, style };
  });
  return { rows, before, after };
}

// The page waits uncut, is cut once when it is in view, and stays cut. Without
// motion or scripting, LogCut.css shows the finished cut from the start.
export default function LogCut({ text, sample }) {
  const sheet = useRef(null);
  const counter = useRef(null);
  const [run, setRun] = useState(0);
  const [phase, setPhase] = useState("full");
  const { rows, before, after } = useMemo(() => layout(text, sample.compressed), [text, sample]);
  const saved = sample.before - sample.after;
  const cut = before.bars - after.bars;

  useEffect(() => {
    const motion = window.matchMedia("(prefers-reduced-motion: reduce)");
    if (motion.matches || !window.IntersectionObserver) {
      setPhase("done");
      return;
    }
    const page = sheet.current;
    const label = counter.current; // the last frame can come after the page has gone
    let frame;
    let timer;
    function play() {
      observer.disconnect();
      const box = page.getBoundingClientRect();
      for (const row of page.querySelectorAll(".log-row")) {
        const at = (row.getBoundingClientRect().top - box.top) / box.height;
        row.style.setProperty("--at", `${Math.round(at * SWEEP)}ms`);
      }
      setPhase("cutting");
      const start = performance.now();
      frame = requestAnimationFrame(function draw(now) {
        const t = Math.min(1, Math.max(0, (now - start) / SWEEP));
        label.textContent = Math.round(sample.before - saved * t).toLocaleString("en-US");
        if (t < 1) frame = requestAnimationFrame(draw);
      });
      timer = setTimeout(() => setPhase("done"), END);
    }
    function stop() {
      observer.disconnect();
      cancelAnimationFrame(frame);
      clearTimeout(timer);
    }
    function finish() {
      stop();
      setPhase("done");
    }
    const share = Math.min(0.75, (window.innerHeight * 0.55) / Math.max(1, page.offsetHeight));
    const observer = new IntersectionObserver(entries => {
      if (entries.some(entry => entry.isIntersecting && entry.intersectionRatio >= share)) play();
    }, { threshold: share });
    observer.observe(page);
    motion.addEventListener("change", finish);
    return () => {
      stop();
      motion.removeEventListener("change", finish);
    };
  }, [run, sample, saved]);

  function replay() {
    counter.current.textContent = sample.before.toLocaleString("en-US");
    setPhase("full");
    setRun(run + 1);
  }

  return (
    <div className="log-cut" data-phase={phase}
      style={{ "--bars0": before.bars, "--bars1": after.bars, "--keys": before.keys }}>
      <div className="log-sheet" ref={sheet}>
        <div className="log-paper">
          {rows.map(({ line, key, stays, style }, i) => key ? (
            <p key={i} className="log-row log-key" style={style}><code>{line}</code></p>
          ) : (
            <i key={i} className={stays ? "log-row" : "log-row log-drop"} style={style} aria-hidden="true">
              {line.split(/\s+/).map((word, n) => <b key={n} style={{ flexGrow: word.length }} />)}
              <s style={{ flexGrow: Math.max(0, 74 - line.length) }} />
            </i>
          ))}
        </div>
        <div className="log-gone">
          <p>{cut} routine lines cut</p>
          <button type="button" className="log-replay" onClick={replay}>Cut it again</button>
        </div>
        <div className="log-blade" aria-hidden="true" />
      </div>
      <div className="log-total">
        <p aria-hidden="true">
          <strong>
            <span className="log-before" ref={counter}>{sample.before.toLocaleString("en-US")}</span>
            <span className="log-after">{sample.after.toLocaleString("en-US")}</span>
          </strong>
          tokens
        </p>
        <p className="log-saved">
          <b>{(100 * saved / sample.before).toFixed(1)}% saved</b>
          <span>{sample.before.toLocaleString("en-US")} tokens cut to {sample.after.toLocaleString("en-US")}. The slow query and the failed payment stay, word for word.</span>
        </p>
      </div>
    </div>
  );
}
