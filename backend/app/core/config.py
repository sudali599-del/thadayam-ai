from __future__ import annotations

import secrets
from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent.parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)
EXPORTS_DIR = DATA_DIR / "exports"
EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
SCREENSHOTS_DIR = DATA_DIR / "screenshots"
SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR.parent / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Application
    app_name: str = "Thadayam AI"
    app_version: str = "1.0.0"
    environment: str = "development"
    debug: bool = True
    seed_demo_data: bool = True
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"

    # Database (PostgreSQL recommended in production; SQLite seamless local fallback)
    database_url: str = f"sqlite:///{(DATA_DIR / 'thadayam.db').as_posix()}"

    # Security & Encryption
    jwt_secret_key: str = secrets.token_urlsafe(48)
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 480
    # 32-byte URL-safe base64 or hex key derived via SHA-256 for AES-256-GCM
    encryption_master_key: str = "thadayam-dev-master-key-change-in-production-2026"
    data_retention_days: int = 180

    # Privacy & Local LLM
    allow_third_party_ai: bool = False
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "llama3.2:3b"
    ollama_timeout_seconds: float = 15.0

    # Authorized E-Commerce Test Websites
    test_sites_base_url: str = "http://127.0.0.1:8100"
    allowed_ecommerce_domains: str = "127.0.0.1,localhost"

    # Official Platform Credentials (optional; honestly reported if missing)
    telegram_bot_token: str = ""
    telegram_webhook_secret: str = ""

    whatsapp_access_token: str = ""
    whatsapp_phone_number_id: str = ""
    whatsapp_verify_token: str = ""
    whatsapp_api_version: str = "v21.0"

    messenger_page_access_token: str = ""
    messenger_verify_token: str = ""

    instagram_access_token: str = ""
    instagram_business_account_id: str = ""
    instagram_verify_token: str = ""

    x_bearer_token: str = ""
    x_access_token: str = ""
    x_access_token_secret: str = ""
    x_api_key: str = ""
    x_api_secret: str = ""

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def allowed_domain_list(self) -> List[str]:
        return [d.strip().lower() for d in self.allowed_ecommerce_domains.split(",") if d.strip()]


@lru_cache()
def get_settings() -> Settings:
    return Settings()
