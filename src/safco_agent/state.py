from __future__ import annotations

from typing import Any, TypedDict


class CrawlState(TypedDict, total=False):
    category_urls: list[str]
    product_urls: list[str]
    url_categories: dict[str, list[str]]
    pages: list[dict[str, Any]]
    raw_products: list[dict[str, Any]]
    products: list[dict[str, Any]]
    errors: list[dict[str, Any]]
    stats: dict[str, Any]
