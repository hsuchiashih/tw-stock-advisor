"""Claude 決策實作：用 tool use 強制結構化輸出 + prompt caching 省 token。

設計重點（對齊計畫）：
- 提案格式不靠解析自由文字，而是用 tool use 的 input_schema 約束，回傳必為結構化 JSON。
- 穩定不變的部分（基礎指示 + 策略提示詞）放進可快取的 system block；
  變動的市場資料放 user message。回測逐日重複呼叫時，快取大幅降低輸入 token 成本。
- 回傳仍會經過 Pydantic（TradeProposal）+ 風控引擎二次把關。
"""

from __future__ import annotations

from decimal import Decimal

import anthropic

from app.advisor.base import TradingAdvisor
from app.advisor.strategies import Strategy, strategy_prompt
from app.config import settings
from app.models.market import MarketContext
from app.models.proposal import TradeProposal

_BASE_INSTRUCTIONS = (
    "你是一位嚴謹的台股交易研究助理。你的任務是依指定策略，對單一標的提出一筆交易提案，"
    "並清楚寫出進場/出場理由與風險。你只負責研究與提案，不負責也不會送出任何委託單，"
    "最終是否下單由人類決定。請務必透過 submit_trade_proposal 工具回覆，"
    "不要輸出多餘文字。價格需貼近當前市價，數量以整張（1000 股的倍數）為單位，"
    "信心分數需誠實反映把握程度（0~1）。"
)

_PROPOSAL_TOOL = {
    "name": "submit_trade_proposal",
    "description": "提交對該標的的交易提案。",
    "input_schema": {
        "type": "object",
        "properties": {
            "action": {
                "type": "string",
                "enum": ["buy", "sell", "hold"],
                "description": "買進、賣出或觀望",
            },
            "price": {"type": "number", "description": "建議成交價，需貼近市價"},
            "quantity": {
                "type": "integer",
                "description": "股數，須為 1000 的倍數；action 為 hold 時填 0",
            },
            "confidence": {"type": "number", "description": "信心分數 0~1"},
            "reason": {"type": "string", "description": "進場/出場理由，不可空白"},
            "risk": {"type": "string", "description": "風險說明，如停損條件，不可空白"},
        },
        "required": ["action", "price", "quantity", "confidence", "reason", "risk"],
    },
}


def _format_context(ctx: MarketContext, max_bars: int = 60) -> str:
    """把市場上下文轉成精簡文字（只放決策當下可得的資料）。"""
    recent = ctx.kbars[-max_bars:]
    lines = [
        f"標的：{ctx.symbol}" + (f"（{ctx.name}）" if ctx.name else ""),
        f"類型：{'ETF' if ctx.is_etf else '個股'}",
        f"當前價格：{ctx.current_price}",
        f"近 {len(recent)} 日 K 棒（日期 開/高/低/收 量）：",
    ]
    lines += [
        f"{b.ts.isoformat()} {b.open}/{b.high}/{b.low}/{b.close} {b.volume}"
        for b in recent
    ]
    return "\n".join(lines)


class ClaudeAdvisor(TradingAdvisor):
    def __init__(self, model: str | None = None, api_key: str | None = None) -> None:
        self.model = model or settings.claude_model
        self.client = anthropic.Anthropic(api_key=api_key or settings.anthropic_api_key)

    def propose(self, ctx: MarketContext, strategy: Strategy) -> TradeProposal:
        # system：穩定不變 → 標記 cache_control 以享 prompt caching
        system = [
            {"type": "text", "text": _BASE_INSTRUCTIONS},
            {
                "type": "text",
                "text": strategy_prompt(strategy),
                "cache_control": {"type": "ephemeral"},
            },
        ]
        resp = self.client.messages.create(
            model=self.model,
            max_tokens=1024,
            system=system,
            tools=[_PROPOSAL_TOOL],
            tool_choice={"type": "tool", "name": "submit_trade_proposal"},
            messages=[{"role": "user", "content": _format_context(ctx)}],
        )

        tool_input = next(
            (b.input for b in resp.content if b.type == "tool_use"), None
        )
        if tool_input is None:
            raise RuntimeError("Claude 未透過工具回傳提案")

        # 數值轉成 str 再交給 Pydantic，避免 float→Decimal 精度問題
        return TradeProposal(
            symbol=ctx.symbol,
            strategy=strategy.value,
            action=tool_input["action"],
            price=Decimal(str(tool_input["price"])),
            quantity=int(tool_input["quantity"]),
            confidence=float(tool_input["confidence"]),
            reason=tool_input["reason"],
            risk=tool_input["risk"],
        )
