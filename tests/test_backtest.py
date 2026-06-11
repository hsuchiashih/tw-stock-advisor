"""回測引擎與規則型決策器的測試（用合成行情，確定性、零成本）。"""

import pytest

from app.advisor.rule_advisor import RuleAdvisor
from app.advisor.strategies import Strategy
from app.backtest.runner import run_backtest
from app.market.synthetic import make_context
from app.models.proposal import Action, TradeProposal


@pytest.mark.parametrize("strategy", list(Strategy))
def test_rule_advisor_produces_valid_proposal(strategy):
    ctx = make_context("2330", days=60)
    proposal = RuleAdvisor().propose(ctx, strategy)
    assert isinstance(proposal, TradeProposal)  # 通過 Pydantic 即為合法
    assert 0.0 <= proposal.confidence <= 1.0
    if proposal.action == Action.HOLD:
        assert proposal.quantity == 0
    else:
        assert proposal.quantity == 1000


@pytest.mark.parametrize("strategy", list(Strategy))
def test_backtest_runs_and_reports_metrics(strategy):
    result = run_backtest("2330", strategy, RuleAdvisor(), days=20)

    assert result.days == len(result.equity_curve)
    assert result.days > 0
    assert result.final_equity > 0
    assert 0.0 <= result.win_rate <= 1.0
    assert result.trades == len([f for f in result.fills if f.action == "sell"])
    # 權益曲線每點都有日期與數值
    assert all("date" in p and "equity" in p for p in result.equity_curve)
    # 新指標：最大回撤落在 0~1，買進持有基準與權益曲線等長
    assert 0.0 <= result.max_drawdown <= 1.0
    assert len(result.buy_hold_curve) == len(result.equity_curve)
    assert result.buy_hold_curve[0]["date"] == result.equity_curve[0]["date"]
    # K 棒含均線欄位，日期能對上成交明細
    assert result.candles and {"date", "open", "high", "low", "close", "sma10", "sma20"} <= result.candles[0].keys()
    candle_dates = {c["date"] for c in result.candles}
    assert all(f.date in candle_dates for f in result.fills)


def test_backtest_is_deterministic():
    a = run_backtest("2454", Strategy.MOMENTUM, RuleAdvisor(), days=20)
    b = run_backtest("2454", Strategy.MOMENTUM, RuleAdvisor(), days=20)
    assert a.final_equity == b.final_equity
    assert a.total_return == b.total_return
