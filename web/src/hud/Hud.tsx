import { useStore } from "../store";
import TopBar from "./TopBar";
import Intro from "./Intro";
import TourBar from "./TourBar";
import NodePanel from "./NodePanel";
import Legend from "./Legend";

export default function Hud() {
  const phase = useStore((s) => s.phase);
  const pipeline = useStore((s) => s.pipeline);

  if (!pipeline) {
    return (
      <div className="hud">
        <div className="loading">Initializing pipeline…</div>
      </div>
    );
  }

  return (
    <div className="hud">
      <TopBar />
      {phase === "intro" && <Intro />}
      {phase === "tour" && <TourBar />}
      {phase === "explore" && <Legend />}
      <NodePanel />
      {phase === "explore" && (
        <div className="hint">drag to orbit · scroll to zoom · click a node to inspect</div>
      )}
    </div>
  );
}
