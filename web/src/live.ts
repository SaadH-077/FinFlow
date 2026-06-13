import type { Tick } from "./types";

/**
 * High-frequency live state kept OUTSIDE React so the 3D scene can read it
 * every frame without triggering re-renders. The 3D flow particles read
 * `intensity`; the DOM ticker is updated separately at a throttled rate.
 */
export const liveBus = {
  intensity: 0.15, // 0..~1.5 — drives particle speed/brightness, decays over time
  lastTickAt: 0,
  total: 0,
  prices: new Map<string, { price: number; prev: number; side: "buy" | "sell" }>(),
  recent: [] as Tick[], // small ring buffer for the ticker
};

export function recordTick(t: Tick): void {
  liveBus.intensity = Math.min(1.6, liveBus.intensity + 0.14);
  liveBus.lastTickAt = performance.now();
  liveBus.total += 1;
  const prev = liveBus.prices.get(t.symbol);
  liveBus.prices.set(t.symbol, {
    price: t.price,
    prev: prev?.price ?? t.price,
    side: t.side,
  });
  liveBus.recent.push(t);
  if (liveBus.recent.length > 24) liveBus.recent.shift();
}

export function decayIntensity(dt: number): void {
  liveBus.intensity = Math.max(0.12, liveBus.intensity - dt * 0.5);
}
