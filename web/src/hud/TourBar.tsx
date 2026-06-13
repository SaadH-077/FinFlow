import { useEffect } from "react";
import { useStore } from "../store";

export default function TourBar() {
  const pipeline = useStore((s) => s.pipeline);
  const tourIndex = useStore((s) => s.tourIndex);
  const next = useStore((s) => s.nextStation);
  const prev = useStore((s) => s.prevStation);
  const goto = useStore((s) => s.gotoStation);
  const takeControl = useStore((s) => s.takeControl);

  const tour = pipeline?.tour ?? [];
  const nodeById = (id: string) => pipeline?.nodes.find((n) => n.id === id);
  const current = nodeById(tour[tourIndex]);

  // Keyboard navigation for the cinematic spine.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "ArrowRight" || e.key === " ") next();
      else if (e.key === "ArrowLeft") prev();
      else if (e.key === "Escape") takeControl();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [next, prev, takeControl]);

  return (
    <div className="tourbar">
      <div className="tour-steps">
        {tour.map((id, i) => (
          <button
            key={id}
            className={`tour-step ${i === tourIndex ? "active" : i < tourIndex ? "done" : ""}`}
            title={nodeById(id)?.label}
            onClick={() => goto(i)}
          />
        ))}
      </div>
      <div className="tour-label">
        {String(tourIndex + 1).padStart(2, "0")} / {String(tour.length).padStart(2, "0")} ·{" "}
        {current?.label ?? ""}
      </div>
      <div className="tour-controls">
        <button className="icon-btn" onClick={prev} title="Previous (←)">
          ‹
        </button>
        <button className="icon-btn" onClick={next} title="Next (→ / space)">
          ›
        </button>
        <button className="btn btn-ghost" onClick={takeControl} title="Take control (esc)">
          Take control
        </button>
      </div>
    </div>
  );
}
