import { useLayoutEffect, useMemo, useRef, useState } from "react";

const duration = 1150;

// Recorded examples store ranges in the original text. Real requests already
// have a segment diff, including replacements. Never infer removals from lengths.
function cutsFor(sample, input, result) {
  if (result) return result.segments.filter((part) => part.kind !== "added");
  if (sample.parts) return sample.parts;
  const parts = [];
  let previous = 0;
  for (const [start, end] of sample.removed) {
    parts.push({ text: input.slice(previous, start) }, { text: input.slice(start, end), removed: true });
    previous = end;
  }
  parts.push({ text: input.slice(previous) });
  return parts;
}

// The warning and error in the sample log are why the rest can go, so both
// boxes open on the first of them.
const keyLine = /^.* (?:WARN|ERROR) .*$/m;

export function LogLines({ text }) {
  return text.split(/^(.* (?:WARN|ERROR) .*)$/m).map((part, i) =>
    i % 2 ? <span key={i} className="play-key">{part}</span> : part);
}

export function showKeyLine(region, index = 0) {
  const line = region.querySelectorAll(".play-key")[index];
  if (line) region.scrollTop += line.getBoundingClientRect().top - region.getBoundingClientRect().top;
}

// Only animate a bounded excerpt of long inputs. Reserve each word's original
// space until switching directly to the complete, server-produced output.
function sequence(parts, skip) {
  const pieces = [];
  let length = 0;
  let removed = 0;
  for (const part of parts) {
    const from = Math.min(skip, part.text.length);
    skip -= from;
    const text = part.text.slice(from, from + 1600 - length);
    if (part.removed || part.kind === "removed") {
      for (const word of text.match(/\S+\s*|\s+/gu) || []) {
        pieces.push({ text: word, index: removed++ });
      }
    } else {
      pieces.push({ text });
    }
    length += text.length;
    if (length >= 1600) break;
  }
  return { pieces, removed };
}

export function Edits({ parts }) {
  return parts.map((part, i) => {
    const Tag = part.removed || part.kind === "removed" ? "del" : part.kind === "added" ? "ins" : "span";
    return <Tag key={i}>{part.text}</Tag>;
  });
}

// `play` is set once the visitor picks a text or compresses their own. Scrolling
// never starts the count: the result is already on screen by then.
export default function CompressionOutput({ sample, input, result, showEdits, pending, play }) {
  const panel = useRef(null);
  const [replay, setReplay] = useState(0);
  const played = useRef(-1);
  const [running, setRunning] = useState(false);
  const counter = useRef(null);
  const meter = useRef(null);
  const own = sample.id === "draft";
  const log = sample.id === "logs";
  const output = own ? result?.compressed : sample.compressed;
  const count = own ? result?.count : sample;
  const before = count?.before;
  const after = count?.after;
  const saved = count ? before - after : 0;
  const ratio = count ? saved / Math.max(1, before) : 0;
  const diff = Boolean(result && showEdits);
  const canPlay = saved > 0 && !diff;
  const animation = useMemo(
    () => (canPlay ? sequence(cutsFor(sample, input, result), log ? input.search(keyLine) : 0) : null),
    [canPlay, sample, input, result, log],
  );

  useLayoutEffect(() => {
    if (!canPlay || (!play && replay === 0)) return;
    if (played.current === replay) return;
    played.current = replay;
    const motion = window.matchMedia("(prefers-reduced-motion: reduce)");
    if (motion.matches) return;
    const label = counter.current;
    const bar = meter.current;
    const region = panel.current.querySelector(".play-text");
    region.scrollTop = 0;
    const start = performance.now();
    let frame;
    function finish() {
      cancelAnimationFrame(frame);
      label.textContent = after.toLocaleString();
      bar.style.transform = `scaleX(${ratio})`;
      setRunning(false);
    }
    function draw(now) {
      const t = Math.max(0, (now - start) / duration);
      if (t >= 1) return finish();
      const progress = Math.min(1, t / 0.94);
      label.textContent = Math.round(before - saved * progress).toLocaleString();
      bar.style.transform = `scaleX(${Math.max(0.001, ratio * progress)})`;
      frame = requestAnimationFrame(draw);
    }
    setRunning(true);
    draw(start);
    motion.addEventListener("change", finish);
    region.addEventListener("pointerdown", finish);
    region.addEventListener("focus", finish);
    return () => {
      cancelAnimationFrame(frame);
      motion.removeEventListener("change", finish);
      region.removeEventListener("pointerdown", finish);
      region.removeEventListener("focus", finish);
      label.textContent = after.toLocaleString();
      bar.style.transform = `scaleX(${ratio})`;
      setRunning(false);
    };
  }, [play, canPlay, replay, before, after, ratio, saved]);

  const playing = running && canPlay;
  useLayoutEffect(() => {
    if (log && !playing) showKeyLine(panel.current.querySelector(".play-text"));
  }, [log, playing]);

  return (
    <div ref={panel} className={playing ? "is-trimming" : ""}>
      <div className="play-label">
        <span>{diff ? "Changes" : playing ? "Trimming" : "Compressed"}</span>
        {canPlay && (
          <button
            type="button"
            className="play-replay"
            aria-label="Replay compression"
            title="Replay compression"
            onClick={() => setReplay((value) => value + 1)}
          >
            <svg
              width="16"
              height="16"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.8"
              strokeLinecap="round"
              strokeLinejoin="round"
              aria-hidden="true"
            >
              <path d="M3 10a9 9 0 1 1 2 8M3 4v6h6" />
            </svg>
          </button>
        )}
        {count && (
          <strong
            aria-label={after.toLocaleString() + " tokens"}
            style={{
              minWidth: Math.max(before.toLocaleString().length, after.toLocaleString().length) + 7 + "ch",
            }}
          >
            <span aria-hidden="true" ref={counter}>
              {after.toLocaleString()}
            </span>{" "}
            tokens
          </strong>
        )}
        {count && (
          <b>
            {saved === 0 ? "Unchanged" : Math.abs(100 * ratio).toFixed(1) + (saved > 0 ? "% saved" : "% added")}
          </b>
        )}
      </div>
      <div
        className="play-text"
        tabIndex={0}
        role="region"
        aria-label="Compression output"
        aria-busy={playing || pending}
      >
        {diff ? (
          <Edits parts={result.segments} />
        ) : output === undefined ? (
          <span className="play-empty">
            {pending ? "Compressing…" : "Your result and token savings will appear here."}
          </span>
        ) : playing ? (
          <span key={replay} className="cut-sequence" aria-hidden="true">
            {animation.pieces.map(({ text, index }, i) =>
              index === undefined ? (
                log ? <LogLines key={i} text={text} /> : text
              ) : (
                <del key={i} style={{ animationDelay: `${(index / animation.removed) * (duration - 250)}ms` }}>
                  {text}
                </del>
              ),
            )}
          </span>
        ) : (
          log ? <LogLines text={output} /> : output || "All text removed."
        )}
      </div>
      {count && (
        <div className="play-track" aria-hidden="true">
          <span ref={meter} style={{ transform: `scaleX(${Math.abs(saved) / Math.max(1, before, after)})` }} />
        </div>
      )}
    </div>
  );
}
