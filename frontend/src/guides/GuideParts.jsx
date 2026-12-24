import CopyButton from "../CopyButton.jsx";

/** A command or code sample with a copy button. */
export function Code({ children }) {
  return (
    <div className="info-example">
      <pre><code>{children}</code></pre>
      <CopyButton text={children} />
    </div>
  );
}

/** An in-app link: `navigate` keeps the single-page navigation. */
export function PageLink({ href, navigate, children }) {
  return <a href={href} onClick={navigate}>{children}</a>;
}
