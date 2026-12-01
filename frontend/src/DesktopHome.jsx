import { Icon } from "./Home.jsx";
import { GuideTheater } from "./WorkspaceGuide.jsx";
import "./DesktopHome.css";

const workspaces = [
  {
    id: "analyze",
    title: "Analyze",
    icon: "tokens",
    description: "See how models split a prompt and compare its token counts.",
    stage: 1,
  },
  {
    id: "compress",
    title: "Compress",
    icon: "compress",
    description: "Preserve key text, trim the rest, and review what changed.",
    stage: 2,
  },
];

export default function DesktopHome({ navigate }) {
  return (
    <>
      <div className="desktop-home-intro">
        <h1>Work with a prompt</h1>
        <p>Inspect, shorten, and benchmark prompts on this Mac.</p>
      </div>
      <div className="desktop-workspace-grid">
        {workspaces.map(({ id, title, icon, description, stage }) => (
          <a className="desktop-workspace-card" href={`/${id}`} onClick={navigate} key={id}
            aria-labelledby={`desktop-${id}-title`} aria-describedby={`desktop-${id}-description`}>
            <div className="guide-layout desktop-guide-preview" data-stage={stage}>
              <GuideTheater variant={id} stage={stage} />
            </div>
            <div className="desktop-card-caption">
              <span className="desktop-card-icon"><Icon name={icon} size={19} /></span>
              <div>
                <h2 id={`desktop-${id}-title`}>{title}</h2>
                <p id={`desktop-${id}-description`}>{description}</p>
              </div>
            </div>
          </a>
        ))}
      </div>
      <a className="desktop-benchmark-link" href="/benchmarks" onClick={navigate}
        aria-labelledby="desktop-benchmarks-title" aria-describedby="desktop-benchmarks-description">
        <span className="desktop-card-icon"><Icon name="chart" size={19} /></span>
        <div>
          <h2 id="desktop-benchmarks-title">Benchmarks</h2>
          <p id="desktop-benchmarks-description">Compare compression methods and review saved runs.</p>
        </div>
      </a>
    </>
  );
}
