import { useMemo, useRef } from "react";
import { useFrame } from "@react-three/fiber";
import { Line } from "@react-three/drei";
import * as THREE from "three";
import type { PipelineEdge } from "../types";
import { liveBus } from "../live";
import { pos } from "./layout";

interface Segment {
  a: THREE.Vector3;
  b: THREE.Vector3;
  failure: boolean;
}

function buildSegments(edges: PipelineEdge[], failure: boolean): Segment[] {
  return edges.map((e) => ({
    a: pos(e.source),
    b: pos(e.target),
    failure,
  }));
}

/** Glowing packets that travel along the conduits, driven by the live feed. */
function Packets({ segments, count, color, size }: {
  segments: Segment[];
  count: number;
  color: string;
  size: number;
}) {
  const ref = useRef<THREE.InstancedMesh>(null);
  const dummy = useMemo(() => new THREE.Object3D(), []);
  const offsets = useMemo(
    () => Array.from({ length: count }, () => Math.random()),
    [count],
  );

  useFrame((state) => {
    const mesh = ref.current;
    if (!mesh || segments.length === 0) return;
    const t = state.clock.elapsedTime;
    const speed = 0.12 + liveBus.intensity * 0.22;
    for (let i = 0; i < count; i++) {
      const seg = segments[i % segments.length];
      const p = (offsets[i] + t * speed) % 1;
      dummy.position.lerpVectors(seg.a, seg.b, p);
      // fade in/out at the ends, swell in the middle
      const s = size * (0.5 + Math.sin(p * Math.PI) * 0.7);
      dummy.scale.setScalar(s);
      dummy.updateMatrix();
      mesh.setMatrixAt(i, dummy.matrix);
    }
    mesh.instanceMatrix.needsUpdate = true;
  });

  return (
    <instancedMesh ref={ref} args={[undefined, undefined, count]}>
      <sphereGeometry args={[1, 8, 8]} />
      <meshBasicMaterial color={color} transparent opacity={0.95} toneMapped={false} />
    </instancedMesh>
  );
}

export function Flows({ edges }: { edges: PipelineEdge[] }) {
  const mainEdges = useMemo(() => edges.filter((e) => e.main), [edges]);
  const branchEdges = useMemo(
    () => edges.filter((e) => !e.main && e.kind !== "failure"),
    [edges],
  );
  const failureEdges = useMemo(
    () => edges.filter((e) => e.kind === "failure"),
    [edges],
  );

  const mainSegs = useMemo(() => buildSegments(mainEdges, false), [mainEdges]);
  const failSegs = useMemo(() => buildSegments(failureEdges, true), [failureEdges]);

  return (
    <group>
      {/* conduit lines */}
      {mainEdges.map((e, i) => (
        <Line
          key={`m${i}`}
          points={[pos(e.source), pos(e.target)]}
          color="#2b6f9e"
          lineWidth={1.6}
          transparent
          opacity={0.5}
        />
      ))}
      {branchEdges.map((e, i) => (
        <Line
          key={`b${i}`}
          points={[pos(e.source), pos(e.target)]}
          color="#39507a"
          lineWidth={1}
          transparent
          opacity={0.3}
          dashed
          dashSize={0.6}
          gapSize={0.5}
        />
      ))}
      {failureEdges.map((e, i) => (
        <Line
          key={`f${i}`}
          points={[pos(e.source), pos(e.target)]}
          color="#ff5c7a"
          lineWidth={1.2}
          transparent
          opacity={0.45}
          dashed
          dashSize={0.5}
          gapSize={0.4}
        />
      ))}

      <Packets segments={mainSegs} count={Math.max(14, mainSegs.length * 8)} color="#7fe9ff" size={0.16} />
      {failSegs.length > 0 && (
        <Packets segments={failSegs} count={6} color="#ff5c7a" size={0.13} />
      )}
    </group>
  );
}
