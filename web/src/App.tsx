import { useEffect, useRef } from "react";
import { Canvas } from "@react-three/fiber";
import { api, connectTicks } from "./api";
import { recordTick } from "./live";
import { useStore } from "./store";
import type { Tick } from "./types";
import PipelineScene from "./scene/PipelineScene";
import Hud from "./hud/Hud";

export default function App() {
  const setPipeline = useStore((s) => s.setPipeline);
  const setSymbols = useStore((s) => s.setSymbols);
  const applyTicks = useStore((s) => s.applyTicks);
  const buffer = useRef<Tick[]>([]);

  useEffect(() => {
    let mounted = true;
    api.pipeline().then((p) => mounted && setPipeline(p)).catch(console.error);
    api
      .symbols()
      .then((s) => mounted && setSymbols(s.crypto))
      .catch(console.error);

    // High-frequency ticks feed the 3D scene directly; the DOM ticker is
    // refreshed from a buffer at a calm cadence to avoid render thrash.
    const disconnect = connectTicks((t) => {
      recordTick(t);
      buffer.current.push(t);
    });
    const flush = setInterval(() => {
      if (buffer.current.length) {
        applyTicks(buffer.current);
        buffer.current = [];
      }
    }, 350);

    return () => {
      mounted = false;
      disconnect();
      clearInterval(flush);
    };
  }, [setPipeline, setSymbols, applyTicks]);

  return (
    <div className="app-root">
      <Canvas
        gl={{ antialias: true, alpha: false, powerPreference: "high-performance" }}
        dpr={[1, 2]}
        camera={{ position: [-46, 10, 26], fov: 52, near: 0.1, far: 600 }}
      >
        <PipelineScene />
      </Canvas>
      <Hud />
    </div>
  );
}
