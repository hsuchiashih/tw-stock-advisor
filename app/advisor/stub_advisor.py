"""測試/開發用的假決策：固定回傳，不呼叫任何外部 API。

讓我們能在不燒 token、不依賴網路的情況下，把整條交易流程跑完並驗證。
"""

from __future__ import annotations

from app.advisor.base import TradingAdvisor
from app.advisor.strategies import Strategy
from app.models.market import MarketContext
from app.models.proposal import Action, TradeProposal


class StubAdvisor(TradingAdvisor):
    def __init__(self, proposal: TradeProposal | None = None) -> None:
        """可傳入固定提案；未傳則依市場上下文產生一筆整張買進提案。"""
        self._fixed = proposal

    def propose(self, ctx: MarketContext, strategy: Strategy) -> TradeProposal:
        if self._fixed is not None:
            return self._fixed
        return TradeProposal(
            symbol=ctx.symbol,
            action=Action.BUY,
            price=ctx.current_price,
            quantity=1000,
            confidence=0.7,
            reason=f"[stub] 依 {strategy.value} 策略的測試提案",
            risk="[stub] 測試用風險說明：跌破近期低點停損",
            strategy=strategy.value,
        )
