export interface NodeStat {
  label: string;
  value: string | number;
  unit?: string;
}

export interface NodeMetrics {
  status?: "ok" | "warn" | "idle";
  headline?: string;
  stats?: NodeStat[];
}

export interface PipelineNode {
  id: string;
  label: string;
  layer: string;
  kind: string;
  tech: string[];
  summary: string;
  skill: string;
  resilience: string;
  metric_key: string;
  metrics: NodeMetrics;
}

export interface PipelineEdge {
  source: string;
  target: string;
  main: boolean;
  kind?: string;
}

export interface Pipeline {
  nodes: PipelineNode[];
  edges: PipelineEdge[];
  tour: string[];
  source: string;
}

export interface Candle {
  time: number;
  minute: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
  trade_count: number;
}

export interface Kpis {
  symbol: string;
  last_price: number | null;
  change_1h_pct: number | null;
  trades_1h: number;
  notional_1h: number;
  last_trade: string | null;
}

export interface Anomaly {
  symbol: string;
  minute: string;
  time: number;
  close: number | null;
  volume: number | null;
  trade_count: number;
  minute_return: number | null;
  return_zscore: number | null;
  volume_zscore: number | null;
  anomaly_type: string | null;
}

export interface Tick {
  type: string;
  symbol: string;
  price: number;
  quantity: number;
  side: "buy" | "sell";
  ts: number;
}
