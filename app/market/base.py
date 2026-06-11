"""行情層抽象：所有行情來源都實作這個介面。

把「取得市場上下文」抽成介面後，合成行情、永豐 Shioaji、之後的富邦/玉山富果
都能互換，上層（決策、回測、API）不需改動即可換來源。
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from app.models.market import MarketContext


class MarketDataProvider(ABC):
    #: 來源代號，給前端顯示用，例如 "synthetic" / "shioaji"
    source: str = "unknown"

    @abstractmethod
    def get_context(self, symbol: str, days: int = 60) -> MarketContext:
        """取得指定代號、最近 days 個交易日的市場上下文。"""
        raise NotImplementedError

    @abstractmethod
    def list_symbols(self) -> list[dict]:
        """常用標的清單，給前端快選。"""
        raise NotImplementedError
