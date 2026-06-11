"""Shioaji 真實行情煙霧測試：需 SHIOAJI_API_KEY / SECRET_KEY，會實際登入永豐。

無金鑰則跳過。跑法：uv run pytest -m smoke
驗證：能登入、抓到日 K、組出合法的 MarketContext。
"""

import pytest

from app.config import settings
from app.models.market import MarketContext


@pytest.mark.smoke
def test_shioaji_fetches_real_kbars():
    if not (settings.shioaji_api_key and settings.shioaji_secret_key):
        pytest.skip("未設定 Shioaji 金鑰，跳過真實行情測試")

    from app.market.shioaji_provider import ShioajiProvider

    provider = ShioajiProvider(
        api_key=settings.shioaji_api_key,
        secret_key=settings.shioaji_secret_key,
        simulation=settings.shioaji_simulation,
    )
    provider.connect()
    ctx = provider.get_context("2330", days=20)

    assert isinstance(ctx, MarketContext)
    assert ctx.symbol == "2330"
    assert len(ctx.kbars) > 0
    assert ctx.current_price > 0
    # 日 K 應為遞增日期、且 high >= low（由模型驗證）
    dates = [b.ts for b in ctx.kbars]
    assert dates == sorted(dates)


@pytest.mark.smoke
def test_provider_factory_returns_shioaji_when_keys_present():
    if not (settings.shioaji_api_key and settings.shioaji_secret_key):
        pytest.skip("未設定 Shioaji 金鑰，跳過")

    from app.market.provider import data_source, reset_provider

    reset_provider()
    assert data_source() == "shioaji"
    reset_provider()
