"""風控引擎與提案驗證的測試。"""

from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.models.market import KBar, MarketContext
from app.models.proposal import Action, TradeProposal
from app.risk.engine import RiskEngine, RiskLimits, RiskRejection

D = Decimal


def _ctx(price="100") -> MarketContext:
    return MarketContext(
        symbol="2330",
        current_price=D(price),
        kbars=[KBar(ts=date(2026, 6, 9), open=D("99"), high=D("101"), low=D("98"), close=D(price), volume=10000)],
    )


def _proposal(**kw) -> TradeProposal:
    base = dict(
        symbol="2330",
        action=Action.BUY,
        price=D("100"),
        quantity=1000,
        confidence=0.8,
        reason="均線多頭排列",
        risk="跌破 95 停損",
        strategy="動能順勢",
    )
    base.update(kw)
    return TradeProposal(**base)


# --- Pydantic 欄位驗證 ---

def test_proposal_rejects_zero_price():
    with pytest.raises(ValidationError):
        _proposal(price=D("0"))


def test_proposal_rejects_confidence_out_of_range():
    with pytest.raises(ValidationError):
        _proposal(confidence=1.5)


def test_proposal_rejects_blank_reason():
    with pytest.raises(ValidationError):
        _proposal(reason="   ")


def test_hold_must_have_zero_quantity():
    with pytest.raises(ValidationError):
        _proposal(action=Action.HOLD, quantity=1000)


# --- 風控引擎 ---

def test_valid_proposal_passes():
    RiskEngine().check(_proposal(), _ctx())  # 不拋例外即通過


def test_low_confidence_rejected():
    with pytest.raises(RiskRejection, match="信心分數"):
        RiskEngine().check(_proposal(confidence=0.3), _ctx())


def test_price_deviation_rejected():
    # 市價 100，建議價 110 → 偏離 10% > 5%
    with pytest.raises(RiskRejection, match="偏離市價"):
        RiskEngine().check(_proposal(price=D("110")), _ctx("100"))


def test_non_lot_quantity_rejected():
    with pytest.raises(RiskRejection, match="非整張"):
        RiskEngine().check(_proposal(quantity=1500), _ctx())


def test_position_value_over_limit_rejected():
    limits = RiskLimits(max_position_value=D("50000"))
    with pytest.raises(RiskRejection, match="部位金額"):
        RiskEngine(limits).check(_proposal(price=D("100"), quantity=1000), _ctx())


def test_hold_bypasses_risk_checks():
    # HOLD 即使信心低也不檢查
    RiskEngine().check(_proposal(action=Action.HOLD, quantity=0, confidence=0.1), _ctx())
