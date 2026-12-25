import "./ToolIntro.css";

export default function ToolIntro({ title, description, link, href }) {
  function openGuide(event) {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey || !href.startsWith("#")) return;
    const guide = document.getElementById(href.slice(1));
    if (guide instanceof HTMLDetailsElement) guide.open = true;
  }

  return (
    <div className="workspace-intro tool-intro">
      <div>
        <h1>{title}</h1>
        <p>{description}</p>
      </div>
      {href && link && <a className="workspace-guide-link tool-intro-link" href={href} onClick={openGuide}>{link}</a>}
    </div>
  );
}
