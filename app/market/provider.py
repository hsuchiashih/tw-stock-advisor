"""行情來源工廠：有永豐金鑰且登入成功就用 Shioaji，否則回退合成行情。

上層（main.py、backtest）一律呼叫這裡的 get_context / list_symbols，
不需要知道背後是真實還是合成行情。Provider 建好後快取，避免重複登入。
"""

from __future__ import annotations

import logging

from app.config import settings
from app.market.base import MarketDataProvider
from app.market.synthetic import SyntheticProvider
from app.models.market import MarketContext

logger = logging.getLogger(__name__)

_provider: MarketDataProvider | None = None


def _build() -> MarketDataProvider:
    if settings.shioaji_api_key and settings.shioaji_secret_key:
        try:
            from app.market.shioaji_provider import ShioajiProvider

            provider = ShioajiProvider(
                api_key=settings.shioaji_api_key,
                secret_key=settings.shioaji_secret_key,
                simulation=settings.shioaji_simulation,
            )
            provider.connect()
            logger.info("行情來源：永豐 Shioaji（simulation=%s）", settings.shioaji_simulation)
            return provider
        except Exception as e:  # 登入/連線失敗時不讓整個服務掛掉，改用合成行情
            logger.warning("Shioaji 登入失敗，回退合成行情：%s", e)
    else:
        logger.info("未設定 Shioaji 金鑰，使用合成行情")
    return SyntheticProvider()


def get_provider() -> MarketDataProvider:
    global _provider
    if _provider is None:
        _provider = _build()
    return _provider


def reset_provider() -> None:
    """清掉快取（測試或重新登入時用）。"""
    global _provider
    _provider = None


def data_source() -> str:
    return get_provider().source


def get_context(symbol: str, days: int = 60) -> MarketContext:
    return get_provider().get_context(symbol, days)


def list_symbols() -> list[dict]:
    return get_provider().list_symbols()
