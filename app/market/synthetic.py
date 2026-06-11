"""合成行情：在沒有永豐金鑰時，產生可重現的假 K 棒，讓前端畫面先跑起來。

同一個代號每次產生相同資料（以代號雜湊當亂數種子），方便重現與展示。
等 Phase 3 接上 ShioajiProvider 後，前端不需改動即可換成真實行情。
"""

from __future__ import annotations

import hashlib
import random
from datetime import date, timedelta
from decimal import Decimal

from app.market.base import MarketDataProvider
from app.models.market import KBar, MarketContext

_NAMES: dict[str, str] = {
    "2330": "台積電",
    "2317": "鴻海",
    "2454": "聯發科",
    "2412": "中華電",
    "0050": "元大台灣50",
    "0056": "元大高股息",
}


def list_symbols() -> list[dict]:
    """提供前端快選用的常用標的清單。"""
    return [{"symbol": s, "name": n} for s, n in _NAMES.items()]


def is_etf(symbol: str) -> bool:
    return symbol.startswith("00")


def _d2(x: float) -> Decimal:
    return Decimal(str(round(x, 2)))


def make_context(symbol: str, days: int = 60) -> MarketContext:
    """產生指定代號的市場上下文（合成資料，僅供展示）。"""
    seed = int(hashlib.sha256(symbol.encode()).hexdigest(), 16) % (2**32)
    rng = random.Random(seed)

    price = rng.uniform(30, 150)
    today = date.today()
    bars: list[KBar] = []
    for i in range(days):
        d = today - timedelta(days=(days - 1 - i))
        change = rng.uniform(-0.03, 0.03)
        open_p = price
        close_p = max(1.0, price * (1 + change))
        high_p = max(open_p, close_p) * (1 + rng.uniform(0, 0.015))
        low_p = min(open_p, close_p) * (1 - rng.uniform(0, 0.015))
        volume = rng.randint(5_000, 80_000) * 1000
        bars.append(
            KBar(ts=d, open=_d2(open_p), high=_d2(high_p), low=_d2(low_p), close=_d2(close_p), volume=volume)
        )
        price = close_p

    return MarketContext(
        symbol=symbol,
        name=_NAMES.get(symbol, "模擬股"),
        is_etf=is_etf(symbol),
        current_price=_d2(price),
        kbars=bars,
    )


class SyntheticProvider(MarketDataProvider):
    """合成行情來源（無金鑰時的預設）。"""

    source = "synthetic"

    def get_context(self, symbol: str, days: int = 60) -> MarketContext:
        return make_context(symbol, days)

    def list_symbols(self) -> list[dict]:
        return list_symbols()
