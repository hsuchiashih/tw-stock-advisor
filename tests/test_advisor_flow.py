"""端到端流程測試：決策 → 風控 → 記帳，全程用 StubAdvisor，不呼叫任何 API。

這正是把 AI 決策抽成介面的價值：流程能完整驗證，不燒 token、不卡網路。
"""

from datetime import date
from decimal import Decimal

import pytest

from app.accounting.pnl import Fill, Position
from app.advisor.stub_advisor import StubAdvisor
from app.advisor.strategies import Strategy
from app.models.market import KBar, MarketContext
from app.models.proposal import Action, TradeProposal
from app.risk.engine import RiskEngine, RiskRejection

D = Decimal


def _ctx(price="100") -> MarketContext:
    return MarketContext(
        symbol="2330",
        current_price=D(price),
        kbars=[
            KBar(ts=date(2026, 6, d), open=D("99"), high=D("101"), low=D("98"), close=D(price), volume=10000)
            for d in range(1, 6)
        ],
    )


def test_decision_to_risk_to_accounting():
    advisor = StubAdvisor()
    risk = RiskEngine()
    pos = Position()

    # 1) 決策：買進
    buy = advisor.propose(_ctx("100"), Strategy.MOMENTUM)
    assert buy.action == Action.BUY
    # 2) 風控放行
    risk.check(buy, _ctx("100"))
    # 3) 記帳
    pos.apply(Fill("buy", buy.price, buy.quantity))
    assert pos.open_shares == 1000

    # 換一個固定的賣出提案走同一條流程
    sell = TradeProposal(
        symbol="2330", action=Action.SELL, price=D("110"), quantity=1000,
        confidence=0.8, reason="達到目標價", risk="跌破均線轉弱", strategy="動能順勢",
    )
    risk.check(sell, _ctx("110"))
    pos.apply(Fill("sell", sell.price, sell.quantity))

    assert pos.open_shares == 0
    # 對應 test_pnl 的單筆來回：買 100 賣 110 → 已實現 9372
    assert pos.realized_pnl == D("9372")


def test_risk_blocks_bad_stub_proposal():
    # 用固定的低信心提案，應被風控擋下（流程在送單前就中止）
    bad = TradeProposal(
        symbol="2330", action=Action.BUY, price=D("100"), quantity=1000,
        confidence=0.2, reason="賭一把", risk="無", strategy="動能順勢",
    )
    advisor = StubAdvisor(proposal=bad)
    proposal = advisor.propose(_ctx("100"), Strategy.MOMENTUM)
    with pytest.raises(RiskRejection):
        RiskEngine().check(proposal, _ctx("100"))


@pytest.mark.smoke
def test_claude_advisor_smoke():
    """需 ANTHROPIC_API_KEY，會實際呼叫 Claude；無金鑰則跳過。

    驗證：Claude 透過 tool use 回傳的提案能通過 Pydantic 驗證，且為結構化提案。
    跑法：uv run pytest -m smoke
    """
    from app.config import settings

    if not settings.anthropic_api_key:
        pytest.skip("未設定 ANTHROPIC_API_KEY，跳過 Claude 煙霧測試")

    from app.advisor.claude_advisor import ClaudeAdvisor

    proposal = ClaudeAdvisor().propose(_ctx("100"), Strategy.MOMENTUM)
    assert isinstance(proposal, TradeProposal)
    assert proposal.symbol == "2330"
    assert 0.0 <= proposal.confidence <= 1.0
    assert proposal.reason.strip()
