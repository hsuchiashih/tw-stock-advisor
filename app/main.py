"""FastAPI 後端：提供前端「選策略 → 產生提案 → 人工批准 → 記帳/損益」的 API。

預設用 StubAdvisor + 合成行情，無需任何金鑰即可運作；
若已設定 ANTHROPIC_API_KEY 且請求帶 use_claude，則改用真正的 Claude 決策。
帳務存在記憶體（展示用），重啟即清空。
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.accounting.pnl import Fill, Position
from app.advisor.rule_advisor import RuleAdvisor
from app.advisor.strategies import Strategy
from app.backtest.runner import run_backtest
from app.config import settings
from app.market.indicators import sma_series
from app.market.provider import data_source, get_context as make_context, list_symbols
from app.models.market import MarketContext
from app.models.proposal import TradeProposal
from app.risk.engine import RiskEngine, RiskRejection

app = FastAPI(title="台股 AI 決策輔助系統")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

_risk = RiskEngine()
_ledger: dict[str, Position] = {}  # 記憶體帳務：symbol -> Position
_decisions: list[dict] = []  # 決策紀錄（含婉拒），新的在前；展示用，重啟即清空


# --- 請求/回應模型 ---

class ProposeRequest(BaseModel):
    symbol: str = "2330"
    strategy: str = "MOMENTUM"  # Strategy enum 的成員名稱
    use_claude: bool = False


class DecisionRequest(BaseModel):
    symbol: str
    action: str  # buy | sell
    price: float
    quantity: int
    is_etf: bool = False
    approved: bool


class BacktestRequest(BaseModel):
    symbol: str = "2330"
    strategy: str = "MOMENTUM"
    days: int = 20
    use_claude: bool = False


def _advisor(use_claude: bool):
    if use_claude and settings.anthropic_api_key:
        from app.advisor.claude_advisor import ClaudeAdvisor

        return ClaudeAdvisor()
    return RuleAdvisor()


def _strategy(name: str) -> Strategy:
    try:
        return Strategy[name]
    except KeyError:
        raise HTTPException(400, f"未知策略：{name}")


def _market_payload(ctx: MarketContext) -> dict:
    closes = [float(b.close) for b in ctx.kbars]
    sma10 = sma_series(closes, 10)
    sma20 = sma_series(closes, 20)
    recent = ctx.kbars[-40:]
    offset = len(ctx.kbars) - len(recent)
    prev_close = closes[-2] if len(closes) >= 2 else float(ctx.current_price)
    return {
        "symbol": ctx.symbol,
        "name": ctx.name,
        "is_etf": ctx.is_etf,
        "current_price": float(ctx.current_price),
        "change_pct": (float(ctx.current_price) - prev_close) / prev_close if prev_close else 0.0,
        "candles": [
            {
                "date": b.ts.isoformat(),
                "open": float(b.open),
                "high": float(b.high),
                "low": float(b.low),
                "close": float(b.close),
                "sma10": sma10[offset + i],
                "sma20": sma20[offset + i],
            }
            for i, b in enumerate(recent)
        ],
    }


def _proposal_payload(p: TradeProposal) -> dict:
    return {
        "symbol": p.symbol,
        "action": p.action.value,
        "price": float(p.price),
        "quantity": p.quantity,
        "confidence": p.confidence,
        "reason": p.reason,
        "risk": p.risk,
        "strategy": p.strategy,
    }


# --- 端點 ---

@app.get("/api/status")
def status() -> dict:
    """回報行情來源（shioaji / synthetic）與 Claude 是否可用，供前端顯示。"""
    return {
        "data_source": data_source(),
        "claude_available": bool(settings.anthropic_api_key),
        "simulation": settings.shioaji_simulation,
    }


@app.get("/api/strategies")
def list_strategies() -> list[dict]:
    return [{"key": s.name, "label": s.value} for s in Strategy]


@app.get("/api/symbols")
def get_symbols() -> list[dict]:
    """常用標的清單，給前端快選用。"""
    return list_symbols()


@app.get("/api/decisions")
def get_decisions() -> dict:
    return {"decisions": _decisions}


@app.post("/api/propose")
def propose(req: ProposeRequest) -> dict:
    ctx = make_context(req.symbol)
    proposal = _advisor(req.use_claude).propose(ctx, _strategy(req.strategy))

    try:
        _risk.check(proposal, ctx)
        risk_result = {"approved": True, "message": "通過風控檢查"}
    except RiskRejection as e:
        risk_result = {"approved": False, "message": str(e)}

    return {
        "market": _market_payload(ctx),
        "proposal": _proposal_payload(proposal),
        "risk": risk_result,
        "used_claude": req.use_claude and bool(settings.anthropic_api_key),
        "source": data_source(),
    }


@app.post("/api/decision")
def decision(req: DecisionRequest) -> dict:
    """人工批准/婉拒。批准且為買賣才會進帳；不論批准與否都留決策紀錄。"""
    ctx = make_context(req.symbol)
    action_label = {"buy": "買進", "sell": "賣出"}.get(req.action, req.action)
    summary = f"{action_label} {req.symbol} × {req.quantity:,} 股 @ {req.price}"

    def _record(approved: bool) -> None:
        _decisions.insert(
            0,
            {
                "ts": datetime.now().strftime("%m-%d %H:%M:%S"),
                "symbol": req.symbol,
                "name": ctx.name,
                "action": req.action,
                "price": req.price,
                "quantity": req.quantity,
                "approved": approved,
            },
        )

    if not req.approved:
        _record(False)
        return {"recorded": False, "message": f"已婉拒：{summary}", "portfolio": _portfolio(), "decisions": _decisions}
    if req.action not in ("buy", "sell"):
        raise HTTPException(400, "只有 buy/sell 可記帳")

    pos = _ledger.setdefault(req.symbol, Position())
    try:
        pos.apply(Fill(side=req.action, price=Decimal(str(req.price)), shares=req.quantity, is_etf=req.is_etf))
    except ValueError as e:
        raise HTTPException(400, str(e))

    _record(True)
    return {"recorded": True, "message": f"已批准並記帳：{summary}", "portfolio": _portfolio(), "decisions": _decisions}


@app.post("/api/backtest")
def backtest(req: BacktestRequest) -> dict:
    days = max(5, min(req.days, 120))  # 限制範圍，避免過長
    result = run_backtest(req.symbol, _strategy(req.strategy), _advisor(req.use_claude), days=days)
    return {
        "symbol": result.symbol,
        "name": result.name,
        "strategy": result.strategy,
        "days": result.days,
        "initial_equity": result.initial_equity,
        "final_equity": result.final_equity,
        "total_return": result.total_return,
        "trades": result.trades,
        "win_rate": result.win_rate,
        "expectancy": result.expectancy,
        "max_drawdown": result.max_drawdown,
        "buy_hold_return": result.buy_hold_return,
        "equity_curve": result.equity_curve,
        "buy_hold_curve": result.buy_hold_curve,
        "candles": result.candles,
        "fills": [vars(f) for f in result.fills],
        "used_claude": req.use_claude and bool(settings.anthropic_api_key),
        "source": data_source(),
    }


@app.get("/api/portfolio")
def get_portfolio() -> dict:
    return {"portfolio": _portfolio()}


def _portfolio() -> list[dict]:
    rows = []
    for symbol, pos in _ledger.items():
        ctx = make_context(symbol)
        unrealized = pos.unrealized_pnl(ctx.current_price, is_etf=ctx.is_etf)
        cost_basis = pos.avg_cost * Decimal(pos.open_shares)
        prev_close = float(ctx.kbars[-2].close) if len(ctx.kbars) >= 2 else float(ctx.current_price)
        rows.append(
            {
                "symbol": symbol,
                "name": ctx.name,
                "open_shares": pos.open_shares,
                "avg_cost": float(pos.avg_cost),
                "current_price": float(ctx.current_price),
                "change_pct": (float(ctx.current_price) - prev_close) / prev_close if prev_close else 0.0,
                "realized_pnl": float(pos.realized_pnl),
                "unrealized_pnl": float(unrealized),
                "return_pct": float(unrealized / cost_basis) if cost_basis else 0.0,
            }
        )
    return rows
