import type { Anomaly, Candle, Kpis, Pipeline, Tick } from "./types";

// Same-origin in production (FastAPI serves the SPA); Vite proxies in dev.
const BASE = "";

async function getJSON<T>(path: string): Promise<T> {
  const res = await fetch(`${BASE}${path}`);
  if (!res.ok) throw new Error(`${res.status} ${res.statusText} for ${path}`);
  return res.json() as Promise<T>;
}

export const api = {
  pipeline: () => getJSON<Pipeline>("/api/pipeline"),
  symbols: () => getJSON<{ crypto: string[]; equity: string[] }>("/api/symbols"),
  candles: (symbol: string, hours = 6) =>
    getJSON<{ symbol: string; candles: Candle[] }>(
      `/api/candles?symbol=${encodeURIComponent(symbol)}&hours=${hours}`,
    ),
  kpis: (symbol: string) =>
    getJSON<Kpis>(`/api/kpis?symbol=${encodeURIComponent(symbol)}`),
  anomalies: (limit = 50) =>
    getJSON<{ anomalies: Anomaly[] }>(`/api/anomalies?limit=${limit}`),
  async ask(question: string): Promise<{ sql: string; rows: Record<string, unknown>[] }> {
    const res = await fetch(`${BASE}/api/ask`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail ?? "request failed");
    return data;
  },
};

/** Connect to the live tick WebSocket with auto-reconnect. */
export function connectTicks(onTick: (t: Tick) => void): () => void {
  let ws: WebSocket | null = null;
  let closed = false;
  let retry = 0;

  const open = () => {
    if (closed) return;
    const proto = location.protocol === "https:" ? "wss" : "ws";
    ws = new WebSocket(`${proto}://${location.host}/ws/ticks`);
    ws.onmessage = (ev) => {
      try {
        const msg = JSON.parse(ev.data);
        if (msg.type === "tick") onTick(msg as Tick);
      } catch {
        /* ignore malformed frames */
      }
    };
    ws.onopen = () => (retry = 0);
    ws.onclose = () => {
      if (closed) return;
      retry = Math.min(retry + 1, 6);
      setTimeout(open, 500 * 2 ** retry); // bounded exponential backoff
    };
    ws.onerror = () => ws?.close();
  };

  open();
  return () => {
    closed = true;
    ws?.close();
  };
}
