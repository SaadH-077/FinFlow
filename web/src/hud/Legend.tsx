const ITEMS: { color: string; label: string }[] = [
  { color: "#3fe0d0", label: "Ingestion" },
  { color: "#5b9bff", label: "Streaming" },
  { color: "#f3b24a", label: "Quality / Gold" },
  { color: "#c3cede", label: "Warehouse" },
  { color: "#a78bfa", label: "Serving / LLM" },
  { color: "#ff5c7a", label: "Failure path → DLQ" },
];

export default function Legend() {
  return (
    <div className="legend">
      {ITEMS.map((it) => (
        <div className="legend-row" key={it.label}>
          <span className="swatch" style={{ background: it.color }} />
          {it.label}
        </div>
      ))}
    </div>
  );
}
