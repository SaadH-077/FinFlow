import { useStore } from "../store";

export default function TopBar() {
  const sourceMode = useStore((s) => s.sourceMode);
  const prices = useStore((s) => s.prices);
  useStore((s) => s.tickerSeq); // subscribe so the ticker re-renders on updates

  const live = sourceMode === "postgres";
  const entries = Object.entries(prices).slice(0, 5);

  return (
    <div className="topbar">
      <div className="brand">
        <div className="brand-mark" />
        <div>
          <div className="brand-name">FINFLOW</div>
          <div className="brand-sub">Data Engineering Platform</div>
        </div>
      </div>

      <span className="source-badge">
        <span className={`dot ${live ? "live" : ""}`} />
        {live ? "LIVE · POSTGRES WAREHOUSE" : "DEMO · SYNTHETIC FEED"}
      </span>

      <div className="ticker">
        {entries.map(([sym, p]) => (
          <div className="ticker-item" key={sym}>
            <span className="ticker-sym">{sym}</span>
            <span className={`ticker-price ${p.side === "buy" ? "up" : "down"}`}>
              {p.price.toLocaleString(undefined, { maximumFractionDigits: 2 })}
            </span>
            <span className={p.change >= 0 ? "up" : "down"}>
              {p.change >= 0 ? "▲" : "▼"}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}
