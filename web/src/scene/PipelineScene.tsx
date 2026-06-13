import { useFrame } from "@react-three/fiber";
import { EffectComposer, Bloom, Vignette } from "@react-three/postprocessing";
import { useStore } from "../store";
import { decayIntensity } from "../live";
import Environment from "./Environment";
import { Nodes } from "./Nodes";
import { Flows } from "./Flows";
import CameraRig from "./CameraRig";

function IntensityDecay() {
  // One global hook to bleed off the live-tick intensity each frame.
  useFrame((_, dt) => decayIntensity(dt));
  return null;
}

export default function PipelineScene() {
  const pipeline = useStore((s) => s.pipeline);
  const phase = useStore((s) => s.phase);
  const setActive = useStore((s) => s.setActiveNode);

  return (
    <group onPointerMissed={() => phase === "explore" && setActive(null)}>
      <Environment />
      <IntensityDecay />
      {pipeline && (
        <>
          <Flows edges={pipeline.edges} />
          <Nodes nodes={pipeline.nodes} />
        </>
      )}
      <CameraRig />
      <EffectComposer>
        <Bloom
          intensity={0.85}
          luminanceThreshold={0.18}
          luminanceSmoothing={0.4}
          mipmapBlur
        />
        <Vignette eskil={false} offset={0.18} darkness={0.85} />
      </EffectComposer>
    </group>
  );
}
