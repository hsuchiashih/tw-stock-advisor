"""回測引擎（對齊文章的機制）。

- 用第 d 天決策時，只餵到第 d 天為止的 K 棒（不偷看未來）。
- 成交價用隔一交易日（d+1）的開盤價。
- 走與實盤相同的風控引擎，手續費與證交稅照算。
- 輸出權益曲線、總報酬、勝率、期望值。

決策器可換：預設用 RuleAdvisor（零成本、確定性），也可傳入 ClaudeAdvisor。
帳務用記憶體的 Position + 現金，相當於跑在隔離環境。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

from app.accounting.pnl import (
    FeeConfig,
    Fill,
    Position,
    commission,
    transaction_tax,
)
from app.advisor.base import TradingAdvisor
from app.advisor.strategies import Strategy
from app.market.indicators import sma_series
from app.market.provider import get_context as make_context
from app.models.market import MarketContext
from app.models.proposal import Action
from app.risk.engine import RiskEngine, RiskLimits, RiskRejection


@dataclass
class BacktestFill:
    date: str
    action: str
    price: float
    shares: int


@dataclass
class BacktestResult:
    symbol: str
    name: str
    strategy: str
    days: int
    initial_equity: float
    final_equity: float
    total_return: float
    trades: int  # 已平倉次數
    win_rate: float
    expectancy: float
    max_drawdown: float  # 最大回撤（0~1）
    buy_hold_return: float  # 同期買進持有報酬，當比較基準
    equity_curve: list[dict] = field(default_factory=list)
    buy_hold_curve: list[dict] = field(default_factory=list)
    candles: list[dict] = field(default_factory=list)  # 回測窗口的 K 棒（含均線），供前端標買賣點
    fills: list[BacktestFill] = field(default_factory=list)


def run_backtest(
    symbol: str,
    strategy: Strategy,
    advisor: TradingAdvisor,
    days: int = 20,
    warmup: int = 25,
    lot: int = 1000,
    initial_cash: Decimal = Decimal("1000000"),
    cfg: FeeConfig | None = None,
    limits: RiskLimits | None = None,
) -> BacktestResult:
    cfg = cfg or FeeConfig()
    risk = RiskEngine(limits)

    ctx_full = make_context(symbol, days=days + warmup + 1)
    bars = ctx_full.kbars
    is_etf = ctx_full.is_etf

    pos = Position(cfg=cfg)
    cash = initial_cash
    equity_curve: list[dict] = []
    buy_hold_curve: list[dict] = []
    fills: list[BacktestFill] = []

    # 買進持有基準：第一個可成交日的開盤價進場，之後跟著收盤價走
    bh_base = float(bars[warmup + 1].open)

    # 決策日 d 從 warmup 到倒數第二根（需要 d+1 的開盤價成交）
    for d in range(warmup, len(bars) - 1):
        ctx = MarketContext(
            symbol=symbol,
            name=ctx_full.name,
            is_etf=is_etf,
            current_price=bars[d].close,
            kbars=bars[: d + 1],
        )
        proposal = advisor.propose(ctx, strategy)
        exec_price = bars[d + 1].open

        try:
            if proposal.action != Action.HOLD:
                risk.check(proposal, ctx)
        except RiskRejection:
            proposal = None  # 風控擋下，視同不動作

        if proposal and proposal.action == Action.BUY:
            shares = lot
            fee = commission(exec_price, shares, cfg)
            cost = exec_price * shares + fee
            if cash >= cost:
                pos.apply(Fill("buy", exec_price, shares, is_etf))
                cash -= cost
                fills.append(BacktestFill(bars[d + 1].ts.isoformat(), "buy", float(exec_price), shares))

        elif proposal and proposal.action == Action.SELL and pos.open_shares > 0:
            shares = pos.open_shares
            fee = commission(exec_price, shares, cfg)
            tax = transaction_tax(exec_price, shares, is_etf, cfg)
            pos.apply(Fill("sell", exec_price, shares, is_etf))
            cash += exec_price * shares - fee - tax
            fills.append(BacktestFill(bars[d + 1].ts.isoformat(), "sell", float(exec_price), shares))

        # 當日權益 = 現金 + 持股市值（以成交日收盤價計）
        equity = cash + pos.open_shares * bars[d + 1].close
        equity_curve.append({"date": bars[d + 1].ts.isoformat(), "equity": float(equity)})
        buy_hold_curve.append(
            {"date": bars[d + 1].ts.isoformat(), "equity": float(initial_cash) * float(bars[d + 1].close) / bh_base}
        )

    final_equity = equity_curve[-1]["equity"] if equity_curve else float(initial_cash)
    total_return = (final_equity - float(initial_cash)) / float(initial_cash)

    closed = pos.realized
    wins = [t for t in closed if t.pnl > 0]
    win_rate = len(wins) / len(closed) if closed else 0.0
    expectancy = float(sum((t.pnl for t in closed), Decimal("0")) / len(closed)) if closed else 0.0

    # 最大回撤：權益曲線中峰值到谷底的最大跌幅
    peak = float(initial_cash)
    max_drawdown = 0.0
    for p in equity_curve:
        peak = max(peak, p["equity"])
        max_drawdown = max(max_drawdown, (peak - p["equity"]) / peak)

    buy_hold_return = (buy_hold_curve[-1]["equity"] - float(initial_cash)) / float(initial_cash) if buy_hold_curve else 0.0

    # 回測窗口的 K 棒（均線用全部歷史算，前端可疊圖驗證決策依據）
    closes_all = [float(b.close) for b in bars]
    sma10 = sma_series(closes_all, 10)
    sma20 = sma_series(closes_all, 20)
    candles = [
        {
            "date": b.ts.isoformat(),
            "open": float(b.open),
            "high": float(b.high),
            "low": float(b.low),
            "close": float(b.close),
            "sma10": sma10[i],
            "sma20": sma20[i],
        }
        for i, b in enumerate(bars)
        if i >= warmup
    ]

    return BacktestResult(
        symbol=symbol,
        name=ctx_full.name,
        strategy=strategy.value,
        days=len(equity_curve),
        initial_equity=float(initial_cash),
        final_equity=final_equity,
        total_return=total_return,
        trades=len(closed),
        win_rate=win_rate,
        expectancy=expectancy,
        max_drawdown=max_drawdown,
        buy_hold_return=buy_hold_return,
        equity_curve=equity_curve,
        buy_hold_curve=buy_hold_curve,
        candles=candles,
        fills=fills,
    )
