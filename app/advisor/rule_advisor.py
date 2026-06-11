"""規則型決策器：用簡單技術指標產生買/賣/觀望訊號。

用途：
- 回測需要明確的進出場訊號，但又不想每天呼叫 Claude 燒 token；
  RuleAdvisor 是確定性的、零成本，適合當回測與展示的基準。
- 它一樣實作 TradingAdvisor 介面，與 Stub / Claude 可互換。

注意：訊號只看技術面，不持有部位狀態；要不要真的買賣由上層（回測/前端）依
持倉與風控決定。這裡輸出的是「方向看法」。
"""

from __future__ import annotations

from decimal import Decimal

from app.advisor.base import TradingAdvisor
from app.advisor.strategies import Strategy
from app.models.market import MarketContext
from app.models.proposal import Action, TradeProposal


def _sma(values: list[float], n: int) -> float:
    window = values[-n:]
    return sum(window) / len(window)


def _clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


class RuleAdvisor(TradingAdvisor):
    def __init__(self, lot: int = 1000) -> None:
        self.lot = lot

    def propose(self, ctx: MarketContext, strategy: Strategy) -> TradeProposal:
        action, confidence, reason, risk = self._signal(ctx, strategy)
        quantity = 0 if action == Action.HOLD else self.lot
        return TradeProposal(
            symbol=ctx.symbol,
            action=action,
            price=ctx.current_price,
            quantity=quantity,
            confidence=confidence,
            reason=reason,
            risk=risk,
            strategy=strategy.value,
        )

    def _signal(self, ctx: MarketContext, strategy: Strategy) -> tuple[Action, float, str, str]:
        closes = [float(b.close) for b in ctx.kbars]
        highs = [float(b.high) for b in ctx.kbars]
        lows = [float(b.low) for b in ctx.kbars]
        price = float(ctx.current_price)

        if len(closes) < 21:
            return Action.HOLD, 0.4, "歷史資料不足，暫不進場", "等待足夠均線樣本"

        if strategy == Strategy.MOMENTUM:
            sma = _sma(closes, 10)
            dev = (price - sma) / sma
            conf = _clamp(0.55 + abs(dev) * 4, 0.55, 0.95)
            if price > sma:
                return Action.BUY, conf, f"價格站上 10 日均線（{sma:.1f}），順勢偏多", "跌破均線即出場"
            if price < sma:
                return Action.SELL, conf, f"價格跌破 10 日均線（{sma:.1f}），動能轉弱", "站回均線可再評估"
            return Action.HOLD, 0.4, "價格貼著均線，方向不明", "等待趨勢轉明"

        if strategy == Strategy.MEAN_REVERSION:
            sma = _sma(closes, 20)
            dev = (price - sma) / sma
            conf = _clamp(0.55 + abs(dev) * 5, 0.55, 0.95)
            if dev <= -0.03:
                return Action.BUY, conf, f"偏離 20 日均線 {dev:.1%}（超賣），預期回歸", "續弱破前低停損"
            if dev >= 0.02:
                return Action.SELL, conf, f"高於均線 {dev:.1%}，回歸完成", "若轉強再追"
            return Action.HOLD, 0.4, "價格接近均值，無明顯偏離", "等待超賣訊號"

        if strategy == Strategy.BREAKOUT:
            prior_high = max(highs[-11:-1])
            prior_low = min(lows[-11:-1])
            if price >= prior_high:
                return Action.BUY, 0.78, f"帶量突破前 10 日高點（{prior_high:.1f}）", "假突破跌回區間停損"
            if price <= prior_low:
                return Action.SELL, 0.7, f"跌破前 10 日低點（{prior_low:.1f}）", "區間重整再觀察"
            return Action.HOLD, 0.4, "仍在盤整區間內", "等待帶量突破"

        if strategy == Strategy.VALUE:
            sma = _sma(closes, 20)
            dev = (price - sma) / sma
            conf = _clamp(0.55 + abs(dev) * 4, 0.55, 0.9)
            if price < sma * 0.95:
                return Action.BUY, conf, f"評價偏低（低於均線 {-dev:.1%}），具安全邊際", "基本面轉差即調整"
            if price > sma * 1.05:
                return Action.SELL, conf, f"評價偏高（高於均線 {dev:.1%}），修復完成", "回落至合理價可再進"
            return Action.HOLD, 0.4, "評價接近合理區間", "等待更明顯低估"

        # DIVIDEND：偏長期持有，逢均線下方加碼、不主動賣出
        sma = _sma(closes, 20)
        if price <= sma:
            return Action.BUY, 0.6, f"低於 20 日均線（{sma:.1f}），逢低加碼存股", "長期持有，較不在意短波動"
        return Action.HOLD, 0.4, "價格偏高，暫不加碼，續抱領息", "長期持有"
