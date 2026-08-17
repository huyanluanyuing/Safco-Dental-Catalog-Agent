from pathlib import Path

from safco_agent.discovery import discover_links
from safco_agent.models import PageRecord


fixture_html = Path("tests/fixtures/category_gloves.html").read_text(encoding="utf-8")


def test_discover_links_finds_product_links_and_deduplicates_urls():
    result = discover_links(
        PageRecord(url="https://www.safcodental.com/catalog/gloves", html=fixture_html)
    )

    assert result.product_urls == ["https://www.safcodental.com/product/example-glove"]
    assert result.category_urls == [
        "https://www.safcodental.com/catalog/gloves/nitrile"
    ]


def test_discover_links_accepts_same_host_local_demo_urls():
    page = PageRecord(
        url="http://127.0.0.1:8765/catalog/demo",
        html='<a href="/product/demo-gloves/">Demo product</a>',
    )

    result = discover_links(page)

    assert result.product_urls == ["http://127.0.0.1:8765/product/demo-gloves"]
