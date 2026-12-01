import "./ToolIntro.css";

export default function ToolIntro({ title, description, link, href }) {
  return (
    <div className="workspace-intro tool-intro">
      <div>
        <h1>{title}</h1>
        <p>{description}</p>
      </div>
      <a className="workspace-guide-link tool-intro-link" href={href}>{link}</a>
    </div>
  );
}
