"""Application configuration and runtime LLM mode state."""

import os
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

LLMMode = Literal["mock", "live"]


class Settings:
    """Central settings loaded from environment variables."""

    def __init__(self) -> None:
        env_mode = os.getenv("LLM_MODE", "mock").strip().lower()
        self.llm_mode: LLMMode = "live" if env_mode == "live" else "mock"
        self.llm_base_url: str = os.getenv("LLM_BASE_URL", "https://api.example.com/v1").strip()
        self.llm_api_key: str = os.getenv("LLM_API_KEY", "").strip()
        self.llm_model: str = os.getenv("LLM_MODEL", "your-model-name").strip()
        try:
            self.llm_temperature: float = float(os.getenv("LLM_TEMPERATURE", "0.2"))
        except ValueError:
            self.llm_temperature = 0.2
        self.database_url: str = os.getenv("DATABASE_URL", "sqlite:///./teamflow.db").strip()

    @property
    def has_valid_api_key(self) -> bool:
        """Check whether a non-placeholder API key is configured."""
        key = self.llm_api_key
        return bool(key and key != "your_api_key_here" and not key.startswith("placeholder_key"))


settings = Settings()


def get_llm_mode() -> LLMMode:
    """Return current active runtime LLM mode."""
    return settings.llm_mode


def set_llm_mode(mode: LLMMode) -> LLMMode:
    """Switch runtime LLM mode between mock and live."""
    if mode not in ("mock", "live"):
        raise ValueError(f"Unsupported LLM mode: {mode}")
    if mode == "live" and not settings.has_valid_api_key:
        raise ValueError("未检测到有效的 LLM_API_KEY，请先在 .env 中配置后再切换至 Live 模式。")
    settings.llm_mode = mode
    return settings.llm_mode
