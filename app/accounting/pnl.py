"""損益計算：FIFO 配對 + 台股實際手續費與證交稅。

核心理念（對齊文章）：寧願多算點成本，也不要一個沒扣手續費、自欺欺人的漂亮損益。
- FIFO（先進先出）：每筆賣出配到最早的買進，逐筆算已實現損益。
- 費用實扣：每筆都扣買賣手續費與證交稅；ETF 與個股稅率分開。
- 未實現損益：尚未賣出的部位用即時價計算。

金額一律用 Decimal，手續費/稅依券商慣例無條件捨去到整數元。
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from decimal import ROUND_DOWN, Decimal


@dataclass(frozen=True)
class FeeConfig:
    """費率設定。預設為台股全額費率。"""

    commission_rate: Decimal = Decimal("0.001425")  # 手續費 0.1425%
    commission_min: Decimal = Decimal("20")  # 單筆最低手續費
    commission_discount: Decimal = Decimal("1.0")  # 券商折讓，如 6 折填 0.6
    tax_rate_stock: Decimal = Decimal("0.003")  # 個股證交稅 0.3%
    tax_rate_etf: Decimal = Decimal("0.001")  # ETF 證交稅 0.1%


def _floor_dollar(amount: Decimal) -> Decimal:
    """無條件捨去到整數元（券商計費慣例）。"""
    return amount.quantize(Decimal("1"), rounding=ROUND_DOWN)


def commission(price: Decimal, shares: int, cfg: FeeConfig) -> Decimal:
    """買或賣的手續費（含折讓、最低收費）。"""
    raw = price * Decimal(shares) * cfg.commission_rate * cfg.commission_discount
    return max(_floor_dollar(raw), cfg.commission_min)


def transaction_tax(price: Decimal, shares: int, is_etf: bool, cfg: FeeConfig) -> Decimal:
    """證交稅，僅賣出收取；ETF 與個股稅率不同。"""
    rate = cfg.tax_rate_etf if is_etf else cfg.tax_rate_stock
    return _floor_dollar(price * Decimal(shares) * rate)


@dataclass
class Fill:
    """一筆成交。"""

    side: str  # "buy" | "sell"
    price: Decimal
    shares: int
    is_etf: bool = False


@dataclass
class _Lot:
    """FIFO 佇列中的一個買進批次（含分攤後的每股成本）。"""

    shares: int
    cost_per_share: Decimal  # 已含買進手續費分攤


@dataclass
class RealizedTrade:
    """一筆已實現損益明細（一次賣出可能配對多個買進批次彙總）。"""

    shares: int
    proceeds_net: Decimal  # 賣出淨收入（已扣賣出手續費與稅）
    cost: Decimal  # 配對到的買進成本（已含買進手續費）
    pnl: Decimal  # proceeds_net - cost


@dataclass
class Position:
    """單一標的的部位，依序吃進成交、用 FIFO 算已實現損益。"""

    cfg: FeeConfig = field(default_factory=FeeConfig)
    _lots: deque[_Lot] = field(default_factory=deque)
    realized: list[RealizedTrade] = field(default_factory=list)

    def apply(self, fill: Fill) -> None:
        if fill.side == "buy":
            self._buy(fill)
        elif fill.side == "sell":
            self._sell(fill)
        else:
            raise ValueError(f"未知的買賣別：{fill.side}")

    def _buy(self, fill: Fill) -> None:
        fee = commission(fill.price, fill.shares, self.cfg)
        gross = fill.price * Decimal(fill.shares)
        cost_per_share = (gross + fee) / Decimal(fill.shares)
        self._lots.append(_Lot(shares=fill.shares, cost_per_share=cost_per_share))

    def _sell(self, fill: Fill) -> None:
        if fill.shares > self.open_shares:
            raise ValueError(
                f"賣出股數 {fill.shares} 超過持有 {self.open_shares}，不允許放空"
            )
        fee = commission(fill.price, fill.shares, self.cfg)
        tax = transaction_tax(fill.price, fill.shares, fill.is_etf, self.cfg)
        gross = fill.price * Decimal(fill.shares)
        proceeds_net = gross - fee - tax

        # FIFO 配對買進成本
        remaining = fill.shares
        matched_cost = Decimal("0")
        while remaining > 0:
            lot = self._lots[0]
            take = min(lot.shares, remaining)
            matched_cost += lot.cost_per_share * Decimal(take)
            lot.shares -= take
            remaining -= take
            if lot.shares == 0:
                self._lots.popleft()

        self.realized.append(
            RealizedTrade(
                shares=fill.shares,
                proceeds_net=proceeds_net,
                cost=matched_cost,
                pnl=proceeds_net - matched_cost,
            )
        )

    @property
    def open_shares(self) -> int:
        return sum(lot.shares for lot in self._lots)

    @property
    def realized_pnl(self) -> Decimal:
        return sum((t.pnl for t in self.realized), Decimal("0"))

    @property
    def avg_cost(self) -> Decimal:
        """剩餘部位的加權平均成本（每股，已含買進手續費）。"""
        shares = self.open_shares
        if shares == 0:
            return Decimal("0")
        total = sum((lot.cost_per_share * Decimal(lot.shares) for lot in self._lots), Decimal("0"))
        return total / Decimal(shares)

    def unrealized_pnl(self, current_price: Decimal, is_etf: bool = False) -> Decimal:
        """未實現損益：以即時價賣出剩餘部位（含估算的賣出手續費與稅）後的損益。"""
        shares = self.open_shares
        if shares == 0:
            return Decimal("0")
        fee = commission(current_price, shares, self.cfg)
        tax = transaction_tax(current_price, shares, is_etf, self.cfg)
        proceeds_net = current_price * Decimal(shares) - fee - tax
        cost = self.avg_cost * Decimal(shares)
        return proceeds_net - cost
