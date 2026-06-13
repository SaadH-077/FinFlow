import { useStore } from "../store";

export default function Intro() {
  const beginTour = useStore((s) => s.beginTour);
  const takeControl = useStore((s) => s.takeControl);
  const nodes = useStore((s) => s.pipeline?.nodes ?? []);

  return (
    <div className="intro">
      <div className="intro-card">
        <div className="intro-kicker">Real-Time Financial Data Engineering</div>
        <h1 className="intro-title">
          The pipeline,
          <br />
          as a place you can fly through.
        </h1>
        <p className="intro-sub">
          Live market data streams from ingestion through a Kafka-style bus, a data-quality
          gate, and a bronze→silver→gold warehouse — out to analytics. Every node below is a
          real stage of a production-grade platform. Take the guided flythrough, then explore
          it yourself.
        </p>
        <div className="intro-actions">
          <button className="btn btn-primary" onClick={beginTour}>
            ▶ Begin the flythrough
          </button>
          <button className="btn btn-ghost" onClick={takeControl}>
            Explore freely
          </button>
        </div>
        <div className="intro-meta">
          <span>{nodes.length} STAGES</span>
          <span>STREAMING · BATCH</span>
          <span>KAFKA · DBT · SPARK · AIRFLOW</span>
          <span>QUALITY-GATED</span>
        </div>
      </div>
    </div>
  );
}
