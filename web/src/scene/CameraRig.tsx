import { useEffect, useRef } from "react";
import { useFrame, useThree } from "@react-three/fiber";
import { OrbitControls } from "@react-three/drei";
import * as THREE from "three";
import { useStore } from "../store";
import { cameraFor, INTRO_CAMERA, WORLD_CENTER } from "./layout";

export default function CameraRig() {
  const { camera } = useThree();
  // OrbitControls ref — typed loosely to avoid pulling in three/examples types.
  const controls = useRef<{ target: THREE.Vector3; update: () => void; enabled: boolean } | null>(
    null,
  );

  const phase = useStore((s) => s.phase);
  const activeId = useStore((s) => s.activeNodeId);
  const tourIndex = useStore((s) => s.tourIndex);
  const pipeline = useStore((s) => s.pipeline);

  const desiredPos = useRef(INTRO_CAMERA.position.clone());
  const desiredTarget = useRef(INTRO_CAMERA.target.clone());
  const userControl = useRef(false);
  const focusing = useRef(false);

  useEffect(() => {
    if (phase === "intro") {
      desiredTarget.current.copy(INTRO_CAMERA.target);
      userControl.current = false;
      focusing.current = false;
    } else if (phase === "tour") {
      const id = activeId ?? pipeline?.tour[tourIndex] ?? "source";
      const c = cameraFor(id);
      desiredPos.current.copy(c.position);
      desiredTarget.current.copy(c.target);
      userControl.current = false;
      focusing.current = false;
    } else if (phase === "explore") {
      if (activeId) {
        const c = cameraFor(activeId);
        desiredPos.current.copy(c.position);
        desiredTarget.current.copy(c.target);
        userControl.current = false;
        focusing.current = true;
      } else {
        userControl.current = true;
      }
    }
  }, [phase, activeId, tourIndex, pipeline]);

  useFrame((state, dt) => {
    // Cinematic slow orbit during the intro.
    if (phase === "intro") {
      const t = state.clock.elapsedTime * 0.05;
      desiredPos.current.set(
        INTRO_CAMERA.target.x - 42 * Math.cos(t),
        12 + Math.sin(t * 0.7) * 3,
        34 * Math.sin(t) + 6,
      );
    }

    if (controls.current) {
      controls.current.enabled = phase === "explore" && userControl.current;
    }

    if (!userControl.current) {
      const k = 1 - Math.pow(0.0009, dt); // smooth critically-damped follow
      camera.position.lerp(desiredPos.current, k);
      if (controls.current) {
        controls.current.target.lerp(desiredTarget.current, k);
        controls.current.update();
      } else {
        camera.lookAt(desiredTarget.current);
      }
      if (focusing.current && camera.position.distanceTo(desiredPos.current) < 0.8) {
        focusing.current = false;
        userControl.current = true;
      }
    }
  });

  return (
    <OrbitControls
      ref={controls as never}
      makeDefault
      enablePan={false}
      enableDamping
      dampingFactor={0.08}
      minDistance={6}
      maxDistance={160}
      target={WORLD_CENTER}
    />
  );
}
