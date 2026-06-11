"""設定：從環境變數 / .env 讀取金鑰與模型。金鑰絕不寫死在程式裡。"""

from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Anthropic Claude
    anthropic_api_key: str = ""
    claude_model: str = "claude-haiku-4-5-20251001"

    # 永豐 Shioaji
    shioaji_api_key: str = ""
    shioaji_secret_key: str = ""
    shioaji_simulation: bool = True
    shioaji_ca_path: str = ""
    shioaji_ca_passwd: str = ""
    shioaji_person_id: str = ""


settings = Settings()
