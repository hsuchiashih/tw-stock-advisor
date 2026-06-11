"""風控引擎：在 Pydantic 欄位驗證之上，加業務層的把關。

Pydantic 保證「格式對」（price>0、confidence 0~1、reason 不空…）；
這裡保證「合理」（價格沒偏離市價太多、單筆部位沒超上限、信心夠高才放行）。
回測與實盤走的是同一個風控引擎，確保結果一致。
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from app.models.market import MarketContext
from app.models.proposal import Action, TradeProposal


class RiskRejection(Exception):
    """提案未通過風控時拋出。"""


@dataclass(frozen=True)
class RiskLimits:
    min_confidence: float = 0.5  # 低於此信心不放行
    max_price_deviation: Decimal = Decimal("0.05")  # 建議價偏離市價上限 ±5%
    max_position_value: Decimal = Decimal("500000")  # 單筆部位金額上限（元）
    lot_size: int = 1000  # 一張＝1000 股；要求整張交易


class RiskEngine:
    def __init__(self, limits: RiskLimits | None = None) -> None:
        self.limits = limits or RiskLimits()

    def check(self, proposal: TradeProposal, ctx: MarketContext) -> None:
        """通過則回傳 None；不通過則拋 RiskRejection。"""
        if proposal.action == Action.HOLD:
            return  # HOLD 不下單，免檢

        lim = self.limits

        if proposal.confidence < lim.min_confidence:
            raise RiskRejection(
                f"信心分數 {proposal.confidence} 低於門檻 {lim.min_confidence}"
            )

        deviation = abs(proposal.price - ctx.current_price) / ctx.current_price
        if deviation > lim.max_price_deviation:
            raise RiskRejection(
                f"建議價 {proposal.price} 偏離市價 {ctx.current_price} 達 {deviation:.1%}，"
                f"超過上限 {lim.max_price_deviation:.1%}"
            )

        if proposal.quantity % lim.lot_size != 0:
            raise RiskRejection(
                f"數量 {proposal.quantity} 非整張（{lim.lot_size} 股）的倍數"
            )

        position_value = proposal.price * Decimal(proposal.quantity)
        if position_value > lim.max_position_value:
            raise RiskRejection(
                f"部位金額 {position_value} 超過單筆上限 {lim.max_position_value}"
            )
