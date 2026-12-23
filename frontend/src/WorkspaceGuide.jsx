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
  const guide = guides[variant];
  const [stage, setStage] = useState(0);
  const heading = `${variant}-guide-title`;

  useEffect(() => {
    const anchor = section.current;
    if (window.location.hash === `#${anchor.id}`) {
      anchor.open = true;
      anchor.scrollIntoView();
      anchor.querySelector("summary").focus({ preventScroll: true });
    }
  }, []);

  return (
    <details className="workspace-guide" ref={section} id={`${variant}-guide`}>
      <summary><span>How it works</span><strong id={heading}>{guide.title}</strong></summary>
      <div className="guide-layout" data-stage={stage}>
        <GuideTheater variant={variant} stage={stage} />
        <ol className="guide-steps">
          {guide.steps.map(([label, title, description], index) => (
            <li className="guide-step" key={label}>
              <h3>
                <button type="button" aria-pressed={index === stage} onClick={() => setStage(index)}>
                  <span aria-hidden="true">{String(index + 1).padStart(2, "0")}</span>
                  {title}
                </button>
              </h3>
              <p>{description}</p>
            </li>
          ))}
        </ol>
      </div>
    </details>
  );
}
