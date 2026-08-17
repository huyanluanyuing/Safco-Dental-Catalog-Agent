from pathlib import Path

from safco_agent.classifier import PageType, classify_page
from safco_agent.extractor import extract_products
from safco_agent.models import PageRecord


fixture_html = Path("tests/fixtures/product_example.html").read_text(encoding="utf-8")


def test_classify_product_page_from_json_ld():
    page = PageRecord(
        url="https://www.safcodental.com/product/example-glove", html=fixture_html
    )
    assert classify_page(page) is PageType.PRODUCT


def test_extract_products_reads_product_json_ld():
    products = extract_products(
        PageRecord(
            url="https://www.safcodental.com/product/example-glove",
            html=fixture_html,
        )
    )

    assert products[0]["name"] == "Example Glove"
    assert products[0]["brand"]["name"] == "Example Brand"
    assert products[0]["sku"] == "EX-42"
    assert products[0]["offers"]["price"] == "12.50"


def test_demo_product_requires_gemini_fallback():
    demo_html = Path(
        "demo_site/product/demo-gloves/index.html"
    ).read_text(encoding="utf-8")

    products = extract_products(
        PageRecord(
            url="http://127.0.0.1:8765/product/demo-gloves/",
            html=demo_html,
        )
    )

    assert products == []
