"""FIFO 損益 + 台股手續費/稅的單元測試。預期值皆為手算驗證。"""

from decimal import Decimal

import pytest

from app.accounting.pnl import (
    FeeConfig,
    Fill,
    Position,
    commission,
    transaction_tax,
)

D = Decimal


def test_commission_basic():
    # 100 * 1000 * 0.001425 = 142.5 → 無條件捨去 142
    assert commission(D("100"), 1000, FeeConfig()) == D("142")


def test_commission_min_applies():
    # 10 * 100 * 0.001425 = 1.425 → 1，但最低收 20
    assert commission(D("10"), 100, FeeConfig()) == D("20")


def test_tax_stock_vs_etf():
    cfg = FeeConfig()
    # 個股：110000 * 0.003 = 330
    assert transaction_tax(D("110"), 1000, False, cfg) == D("330")
    # ETF：110000 * 0.001 = 110
    assert transaction_tax(D("110"), 1000, True, cfg) == D("110")


def test_single_round_trip_realized_pnl():
    pos = Position()
    pos.apply(Fill("buy", D("100"), 1000))
    pos.apply(Fill("sell", D("110"), 1000))

    # buy cost_per_share = (100000 + 142) / 1000 = 100.142
    # sell proceeds_net = 110000 - 156(費) - 330(稅) = 109514
    # pnl = 109514 - 100142 = 9372
    assert pos.realized_pnl == D("9372")
    assert pos.open_shares == 0


def test_fifo_partial_match_across_lots():
    pos = Position()
    pos.apply(Fill("buy", D("100"), 1000))  # lot1: 100.142/股
    pos.apply(Fill("buy", D("120"), 1000))  # lot2: 120.171/股
    pos.apply(Fill("sell", D("130"), 1500))

    # proceeds_net = 195000 - 277 - 585 = 194138
    # matched = 1000*100.142 + 500*120.171 = 100142 + 60085.5 = 160227.5
    # pnl = 33910.5
    assert pos.realized_pnl == D("33910.5")
    assert pos.open_shares == 500
    assert pos.avg_cost == D("120.171")


def test_unrealized_pnl():
    pos = Position()
    pos.apply(Fill("buy", D("120"), 1000))
    pos.apply(Fill("sell", D("130"), 500))
    # 剩 500 股，avg_cost = 120.171
    # 即時價 125 賣出估算：fee=floor(62500*0.001425=89.06)=89, tax=floor(187.5)=187
    # proceeds_net = 62500 - 89 - 187 = 62224；cost = 60085.5；unrealized = 2138.5
    assert pos.unrealized_pnl(D("125"), is_etf=False) == D("2138.5")


def test_oversell_rejected():
    pos = Position()
    pos.apply(Fill("buy", D("100"), 1000))
    with pytest.raises(ValueError, match="超過持有"):
        pos.apply(Fill("sell", D("110"), 2000))
