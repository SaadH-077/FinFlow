import { useEffect, useState } from "react";
import { api } from "../api";
import type { Anomaly } from "../types";

export default function AnomalyFeed() {
  const [anomalies, setAnomalies] = useState<Anomaly[]>([]);

  useEffect(() => {
    let active = true;
    api
      .anomalies(8)
      .then((res) => active && setAnomalies(res.anomalies))
      .catch(console.error);
    return () => {
      active = false;
    };
  }, []);

  if (anomalies.length === 0) {
    return (
      <div className="panel-section">
        <div className="section-label">Anomaly feed · z-score detection</div>
        <div className="section-body">No anomalies in the current window.</div>
      </div>
    );
  }

  return (
    <div className="panel-section">
      <div className="section-label">Anomaly feed · gold.fct_anomalies</div>
      {anomalies.map((a, i) => {
        const z = Math.max(a.return_zscore ?? 0, a.volume_zscore ?? 0);
        const when = a.minute ? new Date(a.minute).toLocaleTimeString() : "";
        return (
          <div className="anomaly-row" key={i}>
            <span>
              <strong>{a.symbol}</strong>{" "}
              <span style={{ color: "var(--text-faint)" }}>{when}</span>
            </span>
            <span className="tag">{a.anomaly_type ?? "anomaly"}</span>
            <span className="z">{z.toFixed(1)}σ</span>
          </div>
        );
      })}
    </div>
  );
}
