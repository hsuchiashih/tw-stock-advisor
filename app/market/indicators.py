"""技術指標小工具：給 API 回應與圖表用的序列計算。

決策邏輯（RuleAdvisor）有自己的即時計算；這裡產生「整條序列」，
讓前端能把均線疊在 K 線圖上，使用者得以驗證提案理由。
"""

from __future__ import annotations


def sma_series(values: list[float], n: int) -> list[float | None]:
    """簡單移動平均序列；前 n-1 筆資料不足，回傳 None。"""
    out: list[float | None] = []
    acc = 0.0
    for i, v in enumerate(values):
        acc += v
        if i >= n:
            acc -= values[i - n]
        out.append(round(acc / n, 2) if i >= n - 1 else None)
    return out
