from __future__ import annotations

from dataclasses import dataclass, field
from urllib.parse import urldefrag, urljoin, urlparse

from bs4 import BeautifulSoup

from .models import PageRecord


def _canonical_url(
    base_url: str, href: str | None, allowed_host: str | None = None
) -> str | None:
    if not href:
        return None
    url = urldefrag(urljoin(base_url, href))[0]
    parsed = urlparse(url)
    expected_host = allowed_host or urlparse(base_url).netloc
    if parsed.scheme not in {"http", "https"} or parsed.netloc != expected_host:
        return None
    return url.rstrip("/") or f"{parsed.scheme}://{parsed.netloc}"


@dataclass
class DiscoveryResult:
    category_urls: list[str] = field(default_factory=list)
    product_urls: list[str] = field(default_factory=list)
    next_page_urls: list[str] = field(default_factory=list)


def discover_links(page: PageRecord) -> DiscoveryResult:
    soup = BeautifulSoup(page.html, "lxml")
    categories: set[str] = set()
    products: set[str] = set()
    next_pages: set[str] = set()
    for anchor in soup.select("a[href]"):
        candidate = _canonical_url(page.url, anchor.get("href"))
        if not candidate:
            continue
        path = urlparse(candidate).path
        if path.startswith("/product/"):
            products.add(candidate)
        elif path.startswith("/catalog/") and candidate != page.url.rstrip("/"):
            categories.add(candidate)
        rel = {item.lower() for item in anchor.get("rel", [])}
        label = anchor.get_text(" ", strip=True).lower()
        if "next" in rel or label in {"next", "next page", ">"}:
            next_pages.add(candidate)
    return DiscoveryResult(
        category_urls=sorted(categories),
        product_urls=sorted(products),
        next_page_urls=sorted(next_pages),
    )
