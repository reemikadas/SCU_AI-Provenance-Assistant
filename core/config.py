from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    data_source: str = "csv"
    data_dir: str = str(Path(__file__).resolve().parents[1] / "data")
    db_host: str = ""
    db_port: int = 3306
    db_name: str = ""
    db_user: str = ""
    db_password: str = ""
    db_connect_timeout: int = 10
    db_query_timeout_ms: int = 15_000
    llm_api_key: str = ""
    llm_base_url: str = "https://openrouter.ai/api/v1"
    llm_model: str = "mistralai/devstral-2512"
    llm_fallback_model: str = "cohere/north-mini-code:free"
    llm_max_tokens: int = 1024
    llm_site_url: str = "http://127.0.0.1:5000"
    llm_app_name: str = "AI Provenance Assistant"
    max_query_rows: int = 100
    max_export_rows: int = 50_000
    max_history_messages: int = 6
    max_prompt_chars: int = 32_000
    frontend_url: str = "http://127.0.0.1:5000"
    backend_url: str = "http://127.0.0.1:8000"

    @classmethod
    def from_env(cls) -> "Settings":
        load_dotenv()
        return cls(
            data_source=os.getenv("DATA_SOURCE", "csv").lower(),
            data_dir=os.getenv(
                "DATA_DIR", str(Path(__file__).resolve().parents[1] / "data")
            ),
            db_host=os.getenv("DB_HOST", ""),
            db_port=int(os.getenv("DB_PORT", "3306")),
            db_name=os.getenv("DB_NAME", ""),
            db_user=os.getenv("DB_USER", ""),
            db_password=os.getenv("DB_PASSWORD", ""),
            db_connect_timeout=int(os.getenv("DB_CONNECT_TIMEOUT", "10")),
            db_query_timeout_ms=int(os.getenv("DB_QUERY_TIMEOUT_MS", "15000")),
            llm_api_key=os.getenv("LLM_API_KEY", os.getenv("OPENROUTER_API_KEY", "")),
            llm_base_url=os.getenv("LLM_BASE_URL", "https://openrouter.ai/api/v1"),
            llm_model=os.getenv("LLM_MODEL", "mistralai/devstral-2512"),
            llm_fallback_model=os.getenv(
                "LLM_FALLBACK_MODEL", "cohere/north-mini-code:free"
            ),
            llm_max_tokens=int(os.getenv("LLM_MAX_TOKENS", "1024")),
            llm_site_url=os.getenv("LLM_SITE_URL", "http://127.0.0.1:5000"),
            llm_app_name=os.getenv("LLM_APP_NAME", "AI Provenance Assistant"),
            max_query_rows=int(os.getenv("MAX_QUERY_ROWS", "100")),
            max_export_rows=int(os.getenv("MAX_EXPORT_ROWS", "50000")),
            max_history_messages=int(os.getenv("MAX_HISTORY_MESSAGES", "6")),
            max_prompt_chars=int(os.getenv("MAX_PROMPT_CHARS", "32000")),
            frontend_url=os.getenv("FRONTEND_URL", "http://127.0.0.1:5000"),
            backend_url=os.getenv("BACKEND_URL", "http://127.0.0.1:8000"),
        )

    def validate_runtime(self) -> None:
        required = {"LLM_API_KEY": self.llm_api_key}
        if self.data_source == "mysql":
            required.update(
                {
                    "DB_HOST": self.db_host,
                    "DB_NAME": self.db_name,
                    "DB_USER": self.db_user,
                    "DB_PASSWORD": self.db_password,
                }
            )
        elif self.data_source != "csv":
            raise RuntimeError("DATA_SOURCE must be either csv or mysql.")
        missing = [name for name, value in required.items() if not value]
        if missing:
            raise RuntimeError(f"Missing required environment variables: {', '.join(missing)}")
