"""永豐 Shioaji 行情來源：登入、抓歷史 K 棒、彙整成日 K、取現價。

Shioaji 的 `kbars` 回傳的是「分鐘級」OHLC，這裡手動依交易日彙整成日 K
（開=當日第一分鐘開、高=最高、低=最低、收=最後一分鐘收、量=加總），不依賴 pandas。

只用到行情權限（Market/Data），不涉及下單與憑證。下單（需 CA）留待之後階段。
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from decimal import Decimal

from app.market.base import MarketDataProvider
from app.market.synthetic import list_symbols as _common_symbols
from app.models.market import KBar, MarketContext


def _d2(x: float) -> Decimal:
    return Decimal(str(round(float(x), 2)))


class ShioajiProvider(MarketDataProvider):
    source = "shioaji"

    def __init__(self, api_key: str, secret_key: str, simulation: bool = True) -> None:
        self._api_key = api_key
        self._secret_key = secret_key
        self._simulation = simulation
        self.api = None

    def connect(self) -> None:
        """登入永豐。失敗會丟例外，由上層決定是否回退合成行情。"""
        import shioaji as sj

        api = sj.Shioaji(simulation=self._simulation)
        api.login(api_key=self._api_key, secret_key=self._secret_key, fetch_contract=True)
        self.api = api

    def _contract(self, symbol: str):
        if self.api is None:
            raise RuntimeError("尚未登入 Shioaji，請先呼叫 connect()")
        contract = self.api.Contracts.Stocks[symbol]
        if contract is None:
            raise ValueError(f"找不到股票代號 {symbol}")
        return contract

    def get_context(self, symbol: str, days: int = 60) -> MarketContext:
        contract = self._contract(symbol)

        # 取足夠的日曆天數以涵蓋 days 個交易日（週末/假日會被過濾）
        start = (date.today() - timedelta(days=days * 2 + 15)).isoformat()
        end = date.today().isoformat()
        kb = self.api.kbars(contract, start=start, end=end)

        ts, op, hi, lo, cl, vol = (list(kb.ts), list(kb.Open), list(kb.High), list(kb.Low), list(kb.Close), list(kb.Volume))

        # 分鐘 K 彙整成日 K
        daily: dict[date, dict] = {}
        for i in range(len(ts)):
            d = datetime.fromtimestamp(ts[i] / 1e9).date()
            bar = daily.get(d)
            if bar is None:
                daily[d] = {"o": op[i], "h": hi[i], "l": lo[i], "c": cl[i], "v": vol[i]}
            else:
                bar["h"] = max(bar["h"], hi[i])
                bar["l"] = min(bar["l"], lo[i])
                bar["c"] = cl[i]
                bar["v"] += vol[i]

        bars = [
            KBar(
                ts=d,
                open=_d2(daily[d]["o"]),
                high=_d2(daily[d]["h"]),
                low=_d2(daily[d]["l"]),
                close=_d2(daily[d]["c"]),
                volume=int(daily[d]["v"]),
            )
            for d in sorted(daily)
        ][-days:]

        if not bars:
            raise ValueError(f"{symbol} 在 {start}~{end} 無 K 棒資料")

        # 現價：優先用即時快照，失敗則退回最後一根日 K 收盤
        current = bars[-1].close
        try:
            snap = self.api.snapshots([contract])
            if snap and getattr(snap[0], "close", None):
                current = _d2(snap[0].close)
        except Exception:
            pass

        return MarketContext(
            symbol=symbol,
            name=getattr(contract, "name", symbol),
            is_etf=symbol.startswith("00"),
            current_price=current,
            kbars=bars,
        )

    def list_symbols(self) -> list[dict]:
        # 沿用共用的常用清單；之後可改成從 api.Contracts 動態產生
        return _common_symbols()
