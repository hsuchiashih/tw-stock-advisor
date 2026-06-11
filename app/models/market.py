"""行情資料模型：K 棒、即時報價，以及餵給決策層的市場上下文。"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from pydantic import BaseModel, Field, field_validator


class KBar(BaseModel):
    """單日 K 棒（日線）。"""

    ts: date
    open: Decimal = Field(gt=0)
    high: Decimal = Field(gt=0)
    low: Decimal = Field(gt=0)
    close: Decimal = Field(gt=0)
    volume: int = Field(ge=0, description="成交量（股）")

    @field_validator("high")
    @classmethod
    def _high_is_highest(cls, v: Decimal, info) -> Decimal:
        low = info.data.get("low")
        if low is not None and v < low:
            raise ValueError("high 不可小於 low")
        return v


class Quote(BaseModel):
    """即時報價快照。"""

    symbol: str
    price: Decimal = Field(gt=0)
    ts: date


class MarketContext(BaseModel):
    """餵給 TradingAdvisor 做決策的最小市場資訊。

    刻意只放「決策當下可得」的資料，回測時就靠這個界線確保不偷看未來。
    """

    symbol: str = Field(description="股票代號，如 2330")
    name: str | None = Field(default=None, description="股票名稱")
    is_etf: bool = Field(default=False, description="是否為 ETF（影響證交稅率）")
    current_price: Decimal = Field(gt=0, description="決策當下價格")
    kbars: list[KBar] = Field(description="到決策日為止的歷史日 K（由舊到新）")

    @field_validator("kbars")
    @classmethod
    def _need_history(cls, v: list[KBar]) -> list[KBar]:
        if not v:
            raise ValueError("kbars 不可為空，至少需要一根 K 棒才能決策")
        return v
