from __future__ import annotations

import logging
import math
import uuid
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlparse

from langgraph.checkpoint.memory import MemorySaver
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph

from .classifier import classify_page
from .config import Settings
from .discovery import discover_links
from .extractor import extract_products
from .gemini import GeminiFallback
from .http_client import ScrapeClient
from .models import PageRecord, ProductRecord
from .normalization import normalize_product
from .state import CrawlState
from .storage import SQLiteStore
from .validation import validate_and_deduplicate


logger = logging.getLogger(__name__)


@dataclass
class CrawlSummary:
    pages_fetched: int = 0
    products_discovered: int = 0
    products_extracted: int = 0
    products_persisted: int = 0
    failed_urls: int = 0
    duplicate_products: int = 0
    missing_field_counts: dict[str, int] = field(default_factory=dict)
    errors: list[dict[str, Any]] = field(default_factory=list)


def _category_label(url: str) -> list[str]:
    segment = urlparse(url).path.rstrip("/").split("/")[-1]
    return [segment.replace("-", " ").title()]


def _page_metadata(page: PageRecord) -> dict[str, Any]:
    return {
        "url": page.url,
        "status_code": page.status_code,
        "content_type": page.content_type,
    }


def build_graph(settings: Settings, store: Any, client: Any, checkpointer: Any = None):
    gemini = GeminiFallback(settings.gemini_api_key, settings.gemini_model)

    def discover_node(state: CrawlState) -> dict[str, Any]:
        product_urls: list[str] = []
        raw_products: list[dict[str, Any]] = []
        pages: list[dict[str, Any]] = []
        errors = list(state.get("errors", []))
        url_categories: dict[str, list[str]] = {}
        seed_quota = max(1, math.ceil(settings.max_products / max(len(settings.category_urls), 1)))
        queue = [(url, url) for url in settings.category_urls]
        seen_categories: set[str] = set()
        seed_counts: dict[str, int] = {url: 0 for url in settings.category_urls}
        while queue and len(pages) < settings.max_pages:
            url, seed_url = queue.pop(0)
            if url in seen_categories:
                continue
            seen_categories.add(url)
            try:
                page = client.fetch(url)
                pages.append(_page_metadata(page))
                result = discover_links(page)
                for product_url in result.product_urls:
                    if product_url not in product_urls:
                        product_urls.append(product_url)
                    url_categories.setdefault(product_url, _category_label(seed_url))
                for category_url in result.category_urls + result.next_page_urls:
                    if category_url not in seen_categories and all(
                        queued_url != category_url for queued_url, _ in queue
                    ):
                        queue.append((category_url, seed_url))
                listing_products = extract_products(page)
                if listing_products:
                    remaining = seed_quota - seed_counts[seed_url]
                    if remaining > 0:
                        selected = listing_products[:remaining]
                        raw_products.extend(selected)
                        seed_counts[seed_url] += len(selected)
            except Exception as exc:
                errors.append(
                    {
                        "url": url,
                        "stage": "discover",
                        "error_type": type(exc).__name__,
                        "message": str(exc),
                        "retry_count": settings.max_retries,
                    }
                )
        return {
            "product_urls": product_urls[: settings.max_products],
            "url_categories": url_categories,
            "pages": pages,
            "raw_products": raw_products,
            "errors": errors,
            "stats": {"pages_fetched": len(pages), "products_discovered": len(product_urls)},
        }

    def extract_node(state: CrawlState) -> dict[str, Any]:
        raw_products = list(state.get("raw_products", []))
        pages = list(state.get("pages", []))
        errors = list(state.get("errors", []))
        known_urls = {item.get("url") for item in raw_products}
        for url in state.get("product_urls", [])[: settings.max_products]:
            try:
                page = client.fetch(url)
                pages.append(_page_metadata(page))
                values = extract_products(page)
                if not values and gemini.is_available():
                    fallback = gemini.extract(page.html)
                    if fallback:
                        fallback["url"] = fallback.get("url") or url
                        fallback["source_url"] = url
                        fallback["extraction_method"] = "gemini-fallback"
                        values = [fallback]
                for value in values:
                    value.setdefault("url", url)
                    value.setdefault("source_url", url)
                    if value.get("url") not in known_urls:
                        raw_products.append(value)
                        known_urls.add(value.get("url"))
            except Exception as exc:
                errors.append(
                    {
                        "url": url,
                        "stage": "extract",
                        "error_type": type(exc).__name__,
                        "message": str(exc),
                        "retry_count": settings.max_retries,
                    }
                )
        return {
            "raw_products": raw_products[: settings.max_products],
            "pages": pages,
            "errors": errors,
            "stats": {
                **state.get("stats", {}),
                "pages_fetched": len(pages),
                "products_extracted": len(raw_products),
                "failed_urls": len(errors),
            },
        }

    def normalize_node(state: CrawlState) -> dict[str, Any]:
        products: list[ProductRecord] = []
        category_map = state.get("url_categories", {})
        for raw in state.get("raw_products", []):
            url = raw.get("url") or raw.get("@id") or ""
            category = category_map.get(url) or _category_label(raw.get("source_url", url))
            products.append(normalize_product(raw, category))
        return {"products": [product.model_dump(mode="json") for product in products]}

    def validate_node(state: CrawlState) -> dict[str, Any]:
        products = [ProductRecord.model_validate(item) for item in state.get("products", [])]
        result = validate_and_deduplicate(products)
        return {
            "products": [product.model_dump(mode="json") for product in result.products],
            "stats": {
                **state.get("stats", {}),
                "products_extracted": len(result.products),
                "duplicate_products": result.duplicate_count,
                "missing_field_counts": result.missing_field_counts,
            },
        }

    def persist_node(state: CrawlState) -> dict[str, Any]:
        products = [ProductRecord.model_validate(item) for item in state.get("products", [])]
        persisted = store.upsert_products(products)
        errors = state.get("errors", [])
        if errors and hasattr(store, "record_errors"):
            store.record_errors(errors)
        return {
            "stats": {
                **state.get("stats", {}),
                "products_persisted": persisted,
                "failed_urls": len(errors),
            }
        }

    workflow = StateGraph(CrawlState)
    workflow.add_node("navigator", discover_node)
    workflow.add_node("extractor", extract_node)
    workflow.add_node("normalizer", normalize_node)
    workflow.add_node("validator", validate_node)
    workflow.add_node("persistence", persist_node)
    workflow.add_edge(START, "navigator")
    workflow.add_edge("navigator", "extractor")
    workflow.add_edge("extractor", "normalizer")
    workflow.add_edge("normalizer", "validator")
    workflow.add_edge("validator", "persistence")
    workflow.add_edge("persistence", END)
    return workflow.compile(checkpointer=checkpointer or MemorySaver())


def run_crawl(
    settings: Settings,
    client: Any | None = None,
    store: Any | None = None,
) -> CrawlSummary:
    owns_client = client is None
    owns_store = store is None
    client = client or ScrapeClient(settings)
    store = store or SQLiteStore(settings.database_path)
    settings.output_dir.mkdir(parents=True, exist_ok=True)
    try:
        with SqliteSaver.from_conn_string(str(settings.checkpoint_path)) as checkpointer:
            graph = build_graph(settings, store, client, checkpointer=checkpointer)
            result = graph.invoke(
                {"category_urls": settings.category_urls, "errors": [], "stats": {}},
                config={"configurable": {"thread_id": f"crawl-{uuid.uuid4()}"}},
            )
            stats = result.get("stats", {})
            return CrawlSummary(
                pages_fetched=stats.get("pages_fetched", 0),
                products_discovered=stats.get("products_discovered", 0),
                products_extracted=stats.get("products_extracted", 0),
                products_persisted=stats.get("products_persisted", 0),
                failed_urls=stats.get("failed_urls", 0),
                duplicate_products=stats.get("duplicate_products", 0),
                missing_field_counts=stats.get("missing_field_counts", {}),
                errors=result.get("errors", []),
            )
    finally:
        if owns_client and hasattr(client, "close"):
            client.close()
        if owns_store and hasattr(store, "close"):
            store.close()
