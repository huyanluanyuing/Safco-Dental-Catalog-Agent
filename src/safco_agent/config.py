from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv


DEFAULT_CATEGORY_URLS = [
    "https://www.safcodental.com/catalog/gloves",
    "https://www.safcodental.com/catalog/sutures-surgical-products",
]


def _read_int(name: str, default: int) -> int:
    value = os.getenv(name)
    return int(value) if value else default


def _read_float(name: str, default: float) -> float:
    value = os.getenv(name)
    return float(value) if value else default


@dataclass(frozen=True)
class Settings:
    category_urls: list[str] = field(default_factory=lambda: list(DEFAULT_CATEGORY_URLS))
    request_timeout_seconds: int = 30
    rate_limit_seconds: float = 0.5
    max_retries: int = 3
    max_pages: int = 20
    max_products: int = 100
    output_dir: Path = Path("data")
    checkpoint_path: Path = Path("data/checkpoints.db")
    database_path: Path = Path("data/safco.db")
    user_agent: str = "SafcoCatalogAgent/0.1 (+https://www.safcodental.com/)"
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-2.0-flash"

    @classmethod
    def from_env(cls) -> "Settings":
        load_dotenv()
        raw_urls = os.getenv("SAFCO_CATEGORY_URLS")
        category_urls = [
            item.strip() for item in raw_urls.split(",") if item.strip()
        ] if raw_urls else list(DEFAULT_CATEGORY_URLS)
        output_dir = Path(os.getenv("SAFCO_OUTPUT_DIR", "data"))
        return cls(
            category_urls=category_urls,
            request_timeout_seconds=_read_int("SAFCO_REQUEST_TIMEOUT_SECONDS", 30),
            rate_limit_seconds=max(_read_float("SAFCO_RATE_LIMIT_SECONDS", 0.5), 0.1),
            max_retries=_read_int("SAFCO_MAX_RETRIES", 3),
            max_pages=_read_int("SAFCO_MAX_PAGES", 20),
            max_products=_read_int("SAFCO_MAX_PRODUCTS", 100),
            output_dir=output_dir,
            checkpoint_path=output_dir / "checkpoints.db",
            database_path=output_dir / "safco.db",
            user_agent=os.getenv(
                "SAFCO_USER_AGENT",
                "SafcoCatalogAgent/0.1 (+https://www.safcodental.com/)",
            ),
            gemini_api_key=os.getenv("GOOGLE_GENERATIVE_AI_API_KEY")
            or os.getenv("GEMINI_API_KEY"),
            gemini_model=os.getenv("GEMINI_MODEL") or "gemini-2.0-flash",
        )
