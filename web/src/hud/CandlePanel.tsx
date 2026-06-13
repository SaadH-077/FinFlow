import { useEffect, useRef } from "react";
import {
  createChart,
  ColorType,
  type IChartApi,
  type ISeriesApi,
  type UTCTimestamp,
} from "lightweight-charts";
import { api } from "../api";
import { useStore } from "../store";

export default function CandlePanel() {
  const containerRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const candleRef = useRef<ISeriesApi<"Candlestick"> | null>(null);

  const cryptoSymbols = useStore((s) => s.cryptoSymbols);
  const selectedSymbol = useStore((s) => s.selectedSymbol);
  const selectSymbol = useStore((s) => s.selectSymbol);

  // Create the chart once.
  useEffect(() => {
    if (!containerRef.current) return;
    const chart = createChart(containerRef.current, {
      autoSize: true,
      layout: {
        background: { type: ColorType.Solid, color: "transparent" },
        textColor: "#8a98b2",
        fontFamily: "JetBrains Mono, monospace",
        fontSize: 10,
      },
      grid: {
        vertLines: { color: "rgba(120,150,200,0.06)" },
        horzLines: { color: "rgba(120,150,200,0.06)" },
      },
      timeScale: { timeVisible: true, secondsVisible: false, borderColor: "rgba(120,150,200,0.15)" },
      rightPriceScale: { borderColor: "rgba(120,150,200,0.15)" },
      crosshair: { mode: 0 },
    });
    const series = chart.addCandlestickSeries({
      upColor: "#2ee6a8",
      downColor: "#ff5c7a",
      borderVisible: false,
      wickUpColor: "#2ee6a8",
      wickDownColor: "#ff5c7a",
    });
    chartRef.current = chart;
    candleRef.current = series;
    return () => {
      chart.remove();
      chartRef.current = null;
      candleRef.current = null;
    };
  }, []);

  // Load data whenever the symbol changes.
  useEffect(() => {
    if (!selectedSymbol || !candleRef.current) return;
    let active = true;
    api
      .candles(selectedSymbol, 6)
      .then((res) => {
        if (!active || !candleRef.current) return;
        candleRef.current.setData(
          res.candles.map((c) => ({
            time: c.time as UTCTimestamp,
            open: c.open,
            high: c.high,
            low: c.low,
            close: c.close,
          })),
        );
        chartRef.current?.timeScale().fitContent();
      })
      .catch(console.error);
    return () => {
      active = false;
    };
  }, [selectedSymbol]);

  return (
    <div className="panel-section">
      <div className="section-label">Live candles · 1-minute · gold.fct_ohlcv_1m</div>
      <div className="sym-row">
        {cryptoSymbols.map((s) => (
          <button
            key={s}
            className={`sym-pill ${s === selectedSymbol ? "active" : ""}`}
            onClick={() => selectSymbol(s)}
          >
            {s}
          </button>
        ))}
      </div>
      <div className="chart-wrap" ref={containerRef} />
    </div>
  );
}
