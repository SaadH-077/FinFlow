import * as THREE from "three";
import type { PipelineNode } from "../types";

export type Vec3 = [number, number, number];

/**
 * Canonical 3D position of every pipeline node. The main spine flows left→right
 * and *rises* — a visual metaphor for raw data being refined as it climbs the
 * bronze→silver→gold medallion. Branches sit below / behind the spine.
 */
export const POSITIONS: Record<string, Vec3> = {
  source: [-46, 2, 0],
  stream: [-31, 3, 0],
  consumer: [-16, 2, 0],
  dlq: [-16, -8, 10],
  quality: [-5, 13, -9],
  bronze: [-2, 0, 0],
  silver: [11, 5.5, 0],
  gold: [23, 11, 0],
  spark: [13, -5, 11],
  serving: [37, 14, 0],
  llm: [31, 20, -9],
  observability: [-11, -10, -11],
  governance: [1, -9, 10],
};

const LAYER_COLORS: Record<string, string> = {
  ingestion: "#3fe0d0",
  streaming: "#5b9bff",
  quality: "#f3b24a",
  warehouse: "#9fb0c8",
  serving: "#a78bfa",
  intelligence: "#c084fc",
  ops: "#6b7a96",
};

const NODE_COLORS: Record<string, string> = {
  bronze: "#c9803f",
  silver: "#c3cede",
  gold: "#f3b24a",
  dlq: "#ff5c7a",
  quality: "#f3b24a",
};

export function nodeColor(node: Pick<PipelineNode, "id" | "layer">): string {
  return NODE_COLORS[node.id] ?? LAYER_COLORS[node.layer] ?? "#5b9bff";
}

export function pos(id: string): THREE.Vector3 {
  const p = POSITIONS[id] ?? [0, 0, 0];
  return new THREE.Vector3(p[0], p[1], p[2]);
}

/** Camera position + look-at target for a tour stop at the given node. */
export function cameraFor(id: string): { position: THREE.Vector3; target: THREE.Vector3 } {
  const target = pos(id);
  // A consistent 3/4 framing: down-flow, slightly above, pulled back.
  const offset = new THREE.Vector3(-7.5, 4.5, 15);
  return { position: target.clone().add(offset), target };
}

/** Wide establishing shot used before the tour starts. */
export const INTRO_CAMERA = {
  position: new THREE.Vector3(-46, 12, 30),
  target: new THREE.Vector3(-5, 3, 0),
};

/** Center of mass for orbit controls in free-explore mode. */
export const WORLD_CENTER = new THREE.Vector3(-3, 4, 0);
