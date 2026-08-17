from __future__ import annotations

import json
from typing import Any, Iterator
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from .models import PageRecord


def _json_ld_values(value: Any) -> Iterator[dict[str, Any]]:
    if isinstance(value, dict):
        if value.get("@type") in {"Product", "ItemList"}:
            yield value
        for child in value.get("@graph", []):
            yield from _json_ld_values(child)
    elif isinstance(value, list):
        for item in value:
            yield from _json_ld_values(item)


def _load_json_ld(soup: BeautifulSoup) -> list[dict[str, Any]]:
    values: list[dict[str, Any]] = []
    for script in soup.select('script[type="application/ld+json"]'):
        try:
            parsed = json.loads(script.get_text(strip=True))
        except json.JSONDecodeError:
            continue
        values.extend(_json_ld_values(parsed))
    return values


def _products_from_value(value: dict[str, Any]) -> Iterator[dict[str, Any]]:
    if value.get("@type") == "Product":
        yield value
        return
    for entry in value.get("itemListElement", []):
        item = entry.get("item") if isinstance(entry, dict) else None
        if isinstance(item, dict) and item.get("@type") == "Product":
            yield item


def _fallback_product(page: PageRecord, soup: BeautifulSoup) -> dict[str, Any] | None:
    title = soup.select_one("h1")
    if not title:
        return None
    product = {
        "name": title.get_text(" ", strip=True),
        "url": page.url,
        "source_url": page.url,
        "extraction_method": "html-fallback",
    }
    sku = soup.select_one("[data-product-sku], .sku, [itemprop='sku']")
    if sku:
        product["sku"] = sku.get("content") or sku.get_text(" ", strip=True)
    description = soup.select_one(
        "[itemprop='description'], .product-description, .description"
    )
    if description:
        product["description"] = description.get_text(" ", strip=True)
    return product


def extract_products(page: PageRecord) -> list[dict[str, Any]]:
    soup = BeautifulSoup(page.html, "lxml")
    products: list[dict[str, Any]] = []
    for value in _load_json_ld(soup):
        for product in _products_from_value(value):
            record = dict(product)
            record.setdefault("url", record.get("@id"))
            record["url"] = urljoin(page.url, record.get("url") or page.url)
            record["source_url"] = page.url
            record.setdefault("extraction_method", "json-ld")
            products.append(record)
    if not products:
        fallback = _fallback_product(page, soup)
        if fallback:
            products.append(fallback)
    return products
