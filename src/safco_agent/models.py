from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ProductRecord(BaseModel):
    model_config = ConfigDict(extra="ignore")

    name: str
    brand: str | None = None
    sku: str | None = None
    category_hierarchy: list[str] = Field(default_factory=list)
    url: str
    price: float | None = None
    currency: str | None = None
    unit_pack_size: str | None = None
    availability: str | None = None
    description: str | None = None
    specifications: dict[str, Any] = Field(default_factory=dict)
    image_urls: list[str] = Field(default_factory=list)
    alternative_products: list[str] = Field(default_factory=list)
    source_url: str | None = None
    extraction_method: str = "deterministic"
    extracted_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
    raw_data: dict[str, Any] = Field(default_factory=dict)


class PageRecord(BaseModel):
    url: str
    html: str
    status_code: int = 200
    content_type: str = "text/html"


class CrawlError(BaseModel):
    url: str
    stage: str
    error_type: str
    message: str
    retry_count: int = 0


class CrawlStats(BaseModel):
    pages_fetched: int = 0
    products_discovered: int = 0
    products_extracted: int = 0
    products_persisted: int = 0
    failed_urls: int = 0
    duplicate_products: int = 0
    missing_field_counts: dict[str, int] = Field(default_factory=dict)
