"""交易提案模型。

這是 TradingAdvisor 的輸出，也是整套系統的「合約」：
不論決策來自 Claude 還是 Stub，都必須產出能通過這裡驗證的提案，否則直接擋下。
"""

from __future__ import annotations

from decimal import Decimal
from enum import Enum

from pydantic import BaseModel, Field, field_validator


class Action(str, Enum):
    BUY = "buy"
    SELL = "sell"
    HOLD = "hold"


class TradeProposal(BaseModel):
    """AI 對單一標的的交易提案。

    對齊文章的驗證要求：價格 > 0、數量合法、信心分數落在 0~1、理由不可空白。
    """

    symbol: str = Field(description="股票代號，如 2330")
    action: Action
    price: Decimal = Field(gt=0, description="建議成交價（HOLD 時為參考價）")
    quantity: int = Field(ge=0, description="股數；HOLD 應為 0")
    confidence: float = Field(ge=0.0, le=1.0, description="信心分數 0~1")
    reason: str = Field(min_length=1, description="進場/出場理由，不可空白")
    risk: str = Field(min_length=1, description="風險說明，例如停損條件，不可空白")
    strategy: str = Field(description="採用的策略原型名稱")

    @field_validator("reason", "risk")
    @classmethod
    def _not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("理由/風險不可為空白")
        return v

    @field_validator("quantity")
    @classmethod
    def _qty_matches_action(cls, v: int, info) -> int:
        action = info.data.get("action")
        if action in (Action.BUY, Action.SELL) and v <= 0:
            raise ValueError("BUY/SELL 的數量必須大於 0")
        if action == Action.HOLD and v != 0:
            raise ValueError("HOLD 的數量必須為 0")
        return v
