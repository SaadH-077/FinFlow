"""Live tick feed for the WebSocket endpoint.

In Postgres mode it tails ``bronze.trades`` and streams genuinely-ingested
trades. In demo mode it synthesizes a believable random-walk tick stream from
the demo symbols' last known prices, so the 3D flythrough always feels alive —
the data packets flowing between nodes are driven by this feed.
"""

from __future__ import annotations

import asyncio
import random
import time
from collections.abc import AsyncIterator
from typing import Any

from api.datasource import DataSource, PostgresSource


class LiveFeed:
    def __init__(self, source: DataSource) -> None:
        self.source = source
        self._prices: dict[str, float] = {}

    def _seed_prices(self) -> None:
        for symbol in self.source.crypto_symbols():
            bars = self.source.candles(symbol, hours=1)
            if bars:
                self._prices[symbol] = bars[-1]["close"]

    async def stream(self) -> AsyncIterator[dict[str, Any]]:
        if isinstance(self.source, PostgresSource):
            async for tick in self._tail_postgres(self.source):
                yield tick
        else:
            async for tick in self._synthesize():
                yield tick

    async def _tail_postgres(self, source: PostgresSource) -> AsyncIterator[dict[str, Any]]:
        after_id = 0
        # Start near the tail so we stream fresh trades, not the whole history.
        recent = await asyncio.to_thread(source.latest_trades, 0, 1)
        if recent:
            after_id = max(0, recent[-1]["trade_id"] - 1)
        while True:
            rows = await asyncio.to_thread(source.latest_trades, after_id, 200)
            for r in rows:
                after_id = max(after_id, r["trade_id"])
                yield {
                    "symbol": r["symbol"],
                    "price": r["price"],
                    "quantity": r["quantity"],
                    "side": "sell" if r["quantity"] and False else "buy",
                    "ts": r["ts"] or int(time.time()),
                }
            await asyncio.sleep(1.0)

    async def _synthesize(self) -> AsyncIterator[dict[str, Any]]:
        await asyncio.to_thread(self._seed_prices)
        symbols = list(self._prices) or ["BTCUSDT", "ETHUSDT", "SOLUSDT"]
        for s in symbols:
            self._prices.setdefault(s, 100.0)
        while True:
            symbol = random.choice(symbols)
            price = self._prices[symbol]
            # Mostly small moves, occasionally a larger jump (keeps it lively).
            shock = random.gauss(0, 0.0012) + (random.choice([-1, 1]) * 0.01
                                               if random.random() < 0.02 else 0.0)
            price = max(0.01, price * (1 + shock))
            self._prices[symbol] = price
            yield {
                "symbol": symbol,
                "price": round(price, 2),
                "quantity": round(abs(random.gauss(0.05, 0.04)) + 0.001, 6),
                "side": "buy" if shock >= 0 else "sell",
                "ts": int(time.time()),
            }
            await asyncio.sleep(random.uniform(0.18, 0.6))
