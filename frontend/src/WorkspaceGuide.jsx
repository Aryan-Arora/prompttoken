import { useEffect, useRef, useState } from "react";
import "./WorkspaceGuide.css";

const analyzeInput = "Explain gravity in three words.";
const compressInput = "Please, kindly summarize the report in order to save time.";
const compressOutput = "Summarize the report to save time.";

const guides = {
  analyze: {
    title: "From prompt to tokens",
    steps: [
      ["Prompt", "Start with plain text", `Try “${analyzeInput}” Spaces and punctuation are part of what the tokenizer reads.`],
      ["Token pieces", "See where the text splits", "In o200k_base, “Explain” is one token. The other words in this example include the spaces before them."],
      ["Comparison", "Compare the same text", "This prompt uses 6 tokens with o200k_base and 7 with cl100k_base, which splits “Explain” into “Ex” and “plain.”"],
    ],
  },
  compress: {
    title: "Watch a prompt get shorter",
    steps: [
      ["Original", "Start with the full prompt", `Try “${compressInput}” Rule-based cleanup can trim some of that phrasing.`],
      ["Protected text", "Lock the words that must stay", "Select “the report” and protect it. The compressor copies the selection exactly while editing the surrounding text."],
      ["Output", "Review what changed", `“${compressOutput}” uses 9 tokens instead of 12 with o200k_base. Use the diff to review the changes before copying.`],
    ],
  },
};

const exampleTokens = ["Explain", " gravity", " in", " three", " words", "."];

function useGuideStage(section, steps) {
  const [stage, setStage] = useState(0);

  useEffect(() => {
    const guide = section.current;
    const cards = Array.from(steps.current.children);
    const motion = window.matchMedia("(prefers-reduced-motion: reduce)");
    let frame = null;
    let nearViewport = !window.IntersectionObserver;

    function update() {
      frame = null;
      const viewport = window.innerHeight;
      const { top, bottom } = guide.getBoundingClientRect();
      if (top >= viewport || bottom <= 0) return;

      const readingLine = viewport * 0.52;
      let nextStage = 0;
      if (top < 0 && bottom <= viewport * 0.88) {
        // The last step can settle above the footer before it reaches the reading line.
        nextStage = cards.length - 1;
      } else {
        for (const [index, card] of cards.entries()) {
          if (card.getBoundingClientRect().top > readingLine) break;
          nextStage = index;
        }
      }
      setStage(nextStage);
    }

    function scheduleUpdate() {
      if (frame === null && nearViewport && !motion.matches && !document.hidden) {
        frame = window.requestAnimationFrame(update);
      }
    }

    function refresh() {
      if (motion.matches) setStage(0);
      if (motion.matches || document.hidden || !nearViewport) {
        if (frame !== null) window.cancelAnimationFrame(frame);
        frame = null;
      } else {
        scheduleUpdate();
      }
    }

    const proximity = window.IntersectionObserver && new IntersectionObserver(([entry]) => {
      nearViewport = entry.isIntersecting;
      refresh();
    }, { rootMargin: "120px 0px" });
    proximity?.observe(guide);

    window.addEventListener("scroll", scheduleUpdate, { passive: true });
    window.addEventListener("resize", scheduleUpdate);
    document.addEventListener("visibilitychange", refresh);
    motion.addEventListener?.("change", refresh);
    // Results above the guide can change its position without a scroll event.
    const layout = window.ResizeObserver && new ResizeObserver(scheduleUpdate);
    layout?.observe(guide.closest("main") || guide);
    scheduleUpdate();

    return () => {
      window.removeEventListener("scroll", scheduleUpdate);
      window.removeEventListener("resize", scheduleUpdate);
      document.removeEventListener("visibilitychange", refresh);
      motion.removeEventListener?.("change", refresh);
      proximity?.disconnect();
      layout?.disconnect();
      if (frame !== null) window.cancelAnimationFrame(frame);
    };
  }, [section, steps]);

  return stage;
}

function GuidePlates({ variant }) {
  const analyze = variant === "analyze";

  return (
    <div className="guide-object">
      <div className="guide-plate guide-plate--base" />
      <div className="guide-plate guide-plate--input">
        <span className="guide-plate-label">Prompt</span>
        <div className="guide-prompt-text">
          {analyze ? analyzeInput : compressInput}
        </div>
      </div>
      <div className="guide-plate guide-plate--split">
        <span className="guide-plate-label">{analyze ? "o200k_base" : "Protected selection"}</span>
        {analyze ? (
          <div className="guide-token-list">
            {exampleTokens.map((token) => <span key={token}>{token}</span>)}
          </div>
        ) : (
          <div className="guide-prompt-text">
            Please, kindly summarize <mark>the report</mark> in order to save time.
          </div>
        )}
      </div>
      <div className="guide-plate guide-plate--output">
        <span className="guide-plate-label">{analyze ? "Token count" : "3 tokens saved · o200k_base"}</span>
        {analyze ? (
          <div className="guide-counts">
            <div><strong>6</strong><span>o200k_base</span></div>
            <div><strong>7</strong><span>cl100k_base</span></div>
          </div>
        ) : (
          <div className="guide-prompt-text">Summarize <mark>the report</mark> to save time.</div>
        )}
      </div>
      {!analyze && <div className="guide-offcut"><del>in order</del></div>}
    </div>
  );
}

export function GuideTheater({ variant, stage, showProgress = false }) {
  const { steps } = guides[variant];

  return (
    <div className="guide-theater" aria-hidden="true">
      <div className="guide-floor" />
      <div className="guide-camera"><GuidePlates variant={variant} /></div>
      <div className="guide-stage-name">{steps[stage][0]}</div>
      {showProgress && (
        <>
          <img className="guide-mark" src="/mark.svg" alt="" width="30" height="30" />
          <div className="guide-progress">
            {steps.map(([label], index) => <span key={label} data-current={index === stage || undefined} />)}
          </div>
        </>
      )}
    </div>
  );
}

export default function WorkspaceGuide({ variant }) {
  const section = useRef(null);
  const steps = useRef(null);
  const stage = useGuideStage(section, steps);
  const guide = guides[variant];
  const heading = `${variant}-guide-title`;

  useEffect(() => {
    const anchor = section.current;
    if (window.location.hash === `#${anchor.id}`) {
      anchor.scrollIntoView();
      anchor.focus({ preventScroll: true });
    }
  }, []);

  return (
    <section className="workspace-guide" ref={section} id={`${variant}-guide`}
      aria-labelledby={heading} tabIndex={-1}>
      <h2 id={heading}>{guide.title}</h2>
      <div className="guide-layout" data-stage={stage}>
        <GuideTheater variant={variant} stage={stage} showProgress />
        <ol className="guide-steps" ref={steps}>
          {guide.steps.map(([label, title, description], index) => (
            <li key={label} data-current={index === stage || undefined}>
              <div className="guide-step">
                <h3>{title}</h3>
                <p>{description}</p>
              </div>
            </li>
          ))}
        </ol>
      </div>
    </section>
  );
}
