"""策略原型：把選股風格包成提示詞，決策前先選一種。

對齊文章列出的五種原型。這些字串是「穩定輸入」的一部分——在 Claude 決策時放進
可快取的 system block，回測重複呼叫時能享 prompt caching 省 token。
"""

from __future__ import annotations

from enum import Enum


class Strategy(str, Enum):
    MOMENTUM = "動能順勢"
    MEAN_REVERSION = "均值回歸"
    BREAKOUT = "帶量突破"
    VALUE = "價值低估"
    DIVIDEND = "存股高息"


STRATEGY_PROMPTS: dict[Strategy, str] = {
    Strategy.MOMENTUM: (
        "你採用『動能順勢』策略：順著既有趨勢操作，偏好價格站上均線、"
        "近期相對強勢、成交量配合的標的；趨勢轉弱即出場。"
    ),
    Strategy.MEAN_REVERSION: (
        "你採用『均值回歸』策略：在價格明顯偏離均值（超賣）時找買點，"
        "預期回歸均線；過度延伸或回歸完成即出場。"
    ),
    Strategy.BREAKOUT: (
        "你採用『帶量突破』策略：鎖定盤整後帶量突破關鍵壓力的標的，"
        "量價需同步；假突破或量縮即停損。"
    ),
    Strategy.VALUE: (
        "你採用『價值低估』策略：偏好評價偏低、基本面穩健的標的，"
        "重視安全邊際；評價修復或基本面轉差即調整。"
    ),
    Strategy.DIVIDEND: (
        "你採用『存股高息』策略：偏好穩定配息、殖利率具吸引力的標的，"
        "著眼長期持有與股息累積，較不在意短期波動。"
    ),
}


def strategy_prompt(strategy: Strategy) -> str:
    return STRATEGY_PROMPTS[strategy]
