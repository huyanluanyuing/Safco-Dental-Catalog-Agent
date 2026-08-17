from __future__ import annotations

from enum import Enum
from urllib.parse import urlparse

from bs4 import BeautifulSoup

from .models import PageRecord


class PageType(str, Enum):
    CATEGORY = "category"
    PRODUCT = "product"
    UNKNOWN = "unknown"


def classify_page(page: PageRecord) -> PageType:
    path = urlparse(page.url).path
    if path.startswith("/product/"):
        return PageType.PRODUCT
    soup = BeautifulSoup(page.html, "lxml")
    for script in soup.select('script[type="application/ld+json"]'):
        if '"Product"' in script.get_text() or '"ItemList"' in script.get_text():
            return PageType.PRODUCT if "/product/" in path else PageType.CATEGORY
    if path.startswith("/catalog/"):
        return PageType.CATEGORY
    return PageType.UNKNOWN
