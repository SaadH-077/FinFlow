import { useRef, useState } from "react";
import { useFrame } from "@react-three/fiber";
import { Billboard, Text } from "@react-three/drei";
import * as THREE from "three";
import type { PipelineNode } from "../types";
import { useStore } from "../store";
import { liveBus } from "../live";
import { nodeColor, pos } from "./layout";

function Geometry({ kind }: { kind: string }) {
  switch (kind) {
    case "source":
      return <icosahedronGeometry args={[1.7, 0]} />;
    case "broker":
      return <torusGeometry args={[1.9, 0.55, 16, 40]} />;
    case "gate":
      return <torusGeometry args={[2.1, 0.32, 12, 48]} />;
    case "processor":
      return <octahedronGeometry args={[1.7, 0]} />;
    case "sink":
      return <tetrahedronGeometry args={[1.7, 0]} />;
    case "table":
      return <boxGeometry args={[4.6, 1.1, 4.6]} />;
    case "api":
      return <boxGeometry args={[2.2, 3, 2.2]} />;
    default:
      return <sphereGeometry args={[1.3, 24, 24]} />;
  }
}

export function PipelineNodeMesh({ node }: { node: PipelineNode }) {
  const group = useRef<THREE.Group>(null);
  const mesh = useRef<THREE.Mesh>(null);
  const mat = useRef<THREE.MeshStandardMaterial>(null);
  const ring = useRef<THREE.Mesh>(null);
  const [hovered, setHovered] = useState(false);

  const activeId = useStore((s) => s.activeNodeId);
  const setActive = useStore((s) => s.setActiveNode);
  const phase = useStore((s) => s.phase);

  const color = nodeColor(node);
  const position = pos(node.id);
  const isActive = activeId === node.id;
  const spins = node.kind === "broker" || node.kind === "gate" || node.kind === "processor";
  const status = node.metrics?.status ?? "ok";

  useFrame((_, dt) => {
    if (spins && mesh.current) {
      mesh.current.rotation.y += dt * (node.kind === "broker" ? 0.9 : 0.4);
      mesh.current.rotation.x += dt * 0.12;
    }
    const target = isActive ? 1.18 : hovered ? 1.09 : 1;
    if (group.current) {
      group.current.scale.lerp(new THREE.Vector3(target, target, target), 0.12);
    }
    if (mat.current) {
      const base = status === "warn" ? 0.5 : 0.32;
      const pulse = liveBus.intensity * 0.5 + (isActive ? 0.7 : 0);
      mat.current.emissiveIntensity = THREE.MathUtils.lerp(
        mat.current.emissiveIntensity,
        base + pulse,
        0.1,
      );
    }
    if (ring.current) {
      ring.current.rotation.z += dt * 0.6;
      const s = 1 + Math.sin(performance.now() / 600) * 0.04;
      ring.current.scale.setScalar(isActive ? s * 1.1 : s);
    }
  });

  return (
    <group ref={group} position={position}>
      <mesh
        ref={mesh}
        onClick={(e) => {
          e.stopPropagation();
          setActive(isActive ? null : node.id);
        }}
        onPointerOver={(e) => {
          e.stopPropagation();
          setHovered(true);
          document.body.style.cursor = "pointer";
        }}
        onPointerOut={() => {
          setHovered(false);
          document.body.style.cursor = "auto";
        }}
      >
        <Geometry kind={node.kind} />
        <meshStandardMaterial
          ref={mat}
          color={color}
          emissive={color}
          emissiveIntensity={0.32}
          roughness={0.25}
          metalness={0.6}
        />
      </mesh>

      {/* halo ring for emphasis */}
      <mesh ref={ring} rotation={[Math.PI / 2, 0, 0]}>
        <torusGeometry args={[3.1, 0.035, 8, 64]} />
        <meshBasicMaterial color={color} transparent opacity={isActive ? 0.7 : 0.18} />
      </mesh>

      {/* contact glow on the floor */}
      <pointLight color={color} intensity={isActive ? 9 : 4} distance={14} />

      <Billboard position={[0, node.kind === "table" ? 2.6 : 3.4, 0]}>
        <Text
          fontSize={0.92}
          color="#eef3fb"
          anchorX="center"
          anchorY="middle"
          outlineWidth={0.02}
          outlineColor="#05070d"
          letterSpacing={0.04}
        >
          {node.label.toUpperCase()}
        </Text>
        <Text
          position={[0, -0.95, 0]}
          fontSize={0.46}
          color={color}
          anchorX="center"
          anchorY="middle"
          letterSpacing={0.06}
        >
          {(node.metrics?.headline ?? node.layer).toUpperCase()}
        </Text>
      </Billboard>

      {phase !== "tour" && (
        <Billboard position={[0, node.kind === "table" ? -1.8 : -2.7, 0]}>
          <Text fontSize={0.34} color="#5d6a83" anchorX="center" anchorY="middle">
            {"› click to inspect"}
          </Text>
        </Billboard>
      )}
    </group>
  );
}

export function Nodes({ nodes }: { nodes: PipelineNode[] }) {
  return (
    <>
      {nodes.map((n) => (
        <PipelineNodeMesh key={n.id} node={n} />
      ))}
    </>
  );
}
