import { create } from "zustand";
import type { Pipeline, Tick } from "./types";

export type Phase = "loading" | "intro" | "tour" | "explore";

interface PriceState {
  price: number;
  change: number; // % since previous observed price
  side: "buy" | "sell";
}

interface AppState {
  pipeline: Pipeline | null;
  sourceMode: string;
  phase: Phase;
  tourIndex: number;
  activeNodeId: string | null;
  cryptoSymbols: string[];
  selectedSymbol: string | null;
  prices: Record<string, PriceState>;
  tickerSeq: number; // bumps to nudge the DOM ticker to refresh

  setPipeline: (p: Pipeline) => void;
  setSymbols: (s: string[]) => void;
  setPhase: (phase: Phase) => void;
  beginTour: () => void;
  nextStation: () => void;
  prevStation: () => void;
  gotoStation: (index: number) => void;
  takeControl: () => void;
  setActiveNode: (id: string | null) => void;
  selectSymbol: (s: string) => void;
  applyTicks: (ticks: Tick[]) => void;
}

export const useStore = create<AppState>((set, get) => ({
  pipeline: null,
  sourceMode: "demo",
  phase: "loading",
  tourIndex: 0,
  activeNodeId: null,
  cryptoSymbols: [],
  selectedSymbol: null,
  prices: {},
  tickerSeq: 0,

  setPipeline: (p) =>
    set({
      pipeline: p,
      sourceMode: p.source,
      phase: get().phase === "loading" ? "intro" : get().phase,
    }),

  setSymbols: (s) =>
    set((st) => ({ cryptoSymbols: s, selectedSymbol: st.selectedSymbol ?? s[0] ?? null })),

  setPhase: (phase) => set({ phase }),

  beginTour: () => {
    const tour = get().pipeline?.tour ?? [];
    set({ phase: "tour", tourIndex: 0, activeNodeId: tour[0] ?? null });
  },

  nextStation: () => {
    const { pipeline, tourIndex } = get();
    const tour = pipeline?.tour ?? [];
    if (tourIndex >= tour.length - 1) {
      get().takeControl();
      return;
    }
    const i = tourIndex + 1;
    set({ tourIndex: i, activeNodeId: tour[i] });
  },

  prevStation: () => {
    const { pipeline, tourIndex } = get();
    const tour = pipeline?.tour ?? [];
    const i = Math.max(0, tourIndex - 1);
    set({ tourIndex: i, activeNodeId: tour[i] });
  },

  gotoStation: (index) => {
    const tour = get().pipeline?.tour ?? [];
    const i = Math.max(0, Math.min(index, tour.length - 1));
    set({ phase: "tour", tourIndex: i, activeNodeId: tour[i] });
  },

  takeControl: () => set({ phase: "explore" }),

  setActiveNode: (id) => set({ activeNodeId: id }),

  selectSymbol: (s) => set({ selectedSymbol: s }),

  applyTicks: (ticks) => {
    if (!ticks.length) return;
    const prices = { ...get().prices };
    for (const t of ticks) {
      const prev = prices[t.symbol]?.price ?? t.price;
      prices[t.symbol] = {
        price: t.price,
        change: prev ? (t.price / prev - 1) * 100 : 0,
        side: t.side,
      };
    }
    set({ prices, tickerSeq: get().tickerSeq + 1 });
  },
}));
