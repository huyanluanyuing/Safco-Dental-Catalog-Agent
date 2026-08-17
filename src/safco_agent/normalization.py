from __future__ import annotations

import re
from typing import Any
from urllib.parse import urljoin

from .models import ProductRecord


BASE_URL = "https://www.safcodental.com"


def _text(value: Any) -> str | None:
    if value is None:
        return None
    text = re.sub(r"\s+", " ", str(value)).strip()
    return text or None


def _brand(value: Any) -> str | None:
    if isinstance(value, dict):
        return _text(value.get("name") or value.get("@value"))
    return _text(value)


def _price(value: Any) -> float | None:
    if value is None:
        return None
    match = re.search(r"-?\d+(?:,\d{3})*(?:\.\d+)?", str(value))
    return float(match.group(0).replace(",", "")) if match else None


def _urls(value: Any) -> list[str]:
    values = value if isinstance(value, list) else [value]
    return [urljoin(BASE_URL, item) for item in values if _text(item)]


def _specifications(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return value
    return {}


def normalize_product(raw: dict[str, Any], category_path: list[str]) -> ProductRecord:
    url = urljoin(BASE_URL, _text(raw.get("url") or raw.get("@id")) or BASE_URL)
    sku = _text(raw.get("sku") or raw.get("item_number") or raw.get("product_code"))
    return ProductRecord(
        name=_text(raw.get("name")) or "Unnamed product",
        brand=_brand(raw.get("brand") or raw.get("manufacturer")),
        sku=sku.upper() if sku else None,
        category_hierarchy=[item for item in category_path if _text(item)],
        url=url,
        price=_price(raw.get("price") or (raw.get("offers") or {}).get("price")),
        currency=_text(
            raw.get("currency") or (raw.get("offers") or {}).get("priceCurrency")
        ),
        unit_pack_size=_text(raw.get("unit_pack_size") or raw.get("pack_size")),
        availability=_text(
            raw.get("availability") or (raw.get("offers") or {}).get("availability")
        ),
        description=_text(raw.get("description")),
        specifications=_specifications(raw.get("specifications")),
        image_urls=_urls(raw.get("image") or raw.get("image_urls")),
        alternative_products=_urls(raw.get("alternative_products")),
        source_url=_text(raw.get("source_url")),
        extraction_method=_text(raw.get("extraction_method")) or "deterministic",
        raw_data=raw,
    )
