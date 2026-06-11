"""TradingAdvisor 介面——文章核心設計：把「呼叫 AI 做決策」抽成介面。

好處：測試時塞 StubAdvisor 就能把『決策→風控→記帳』整條流程跑完，
不燒 token、不被網路或模型隨機性卡住。真正的 Claude 實作只是其中一環。
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from app.advisor.strategies import Strategy
from app.models.market import MarketContext
from app.models.proposal import TradeProposal


class TradingAdvisor(ABC):
    @abstractmethod
    def propose(self, ctx: MarketContext, strategy: Strategy) -> TradeProposal:
        """依市場上下文與指定策略，產生一筆交易提案。"""
        raise NotImplementedError
