import { useStore } from "../store";
import CandlePanel from "./CandlePanel";
import AnomalyFeed from "./AnomalyFeed";

// Nodes where it makes sense to surface live market data inside the panel.
const SHOW_CANDLES = new Set(["source", "stream", "consumer", "bronze", "silver", "gold", "serving"]);
const SHOW_ANOMALIES = new Set(["gold", "serving", "llm"]);

export default function NodePanel() {
  const activeId = useStore((s) => s.activeNodeId);
  const pipeline = useStore((s) => s.pipeline);
  const close = useStore((s) => s.setActiveNode);

  const node = pipeline?.nodes.find((n) => n.id === activeId);
  if (!node) return null;

  const stats = node.metrics?.stats ?? [];

  return (
    <div className="node-panel" key={node.id}>
      <button className="panel-close" onClick={() => close(null)}>
        ×
      </button>
      <div className="panel-kicker">{node.layer}</div>
      <h2 className="panel-title">{node.label}</h2>
      <div className="panel-headline">{node.metrics?.headline}</div>

      <div className="tech-row">
        {node.tech.map((t) => (
          <span className="chip" key={t}>
            {t}
          </span>
        ))}
      </div>

      {stats.length > 0 && (
        <div className="stat-grid">
          {stats.map((s) => (
            <div className="stat" key={s.label}>
              <div className="stat-val">
                {typeof s.value === "number" ? s.value.toLocaleString() : s.value}
                {s.unit ? <span style={{ fontSize: 11 }}> {s.unit}</span> : null}
              </div>
              <div className="stat-label">{s.label}</div>
            </div>
          ))}
        </div>
      )}

      <div className="panel-section">
        <div className="section-label">What it does</div>
        <div className="section-body">{node.summary}</div>
      </div>

      <div className="panel-section">
        <div className="section-label">Skill demonstrated</div>
        <div className="section-body">
          <strong>{node.skill}</strong>
        </div>
      </div>

      <div className="panel-section">
        <div className="section-label">Failure handling</div>
        <div className="section-body resilience">{node.resilience}</div>
      </div>

      {SHOW_CANDLES.has(node.id) && <CandlePanel />}
      {SHOW_ANOMALIES.has(node.id) && <AnomalyFeed />}
    </div>
  );
}
