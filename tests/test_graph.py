from pathlib import Path

from safco_agent.config import Settings
from langgraph.checkpoint.memory import MemorySaver

from safco_agent.graph import build_graph, run_crawl
from safco_agent.models import PageRecord


category_html = Path("tests/fixtures/category_gloves.html").read_text(encoding="utf-8")
product_html = Path("tests/fixtures/product_example.html").read_text(encoding="utf-8")


class FakeClient:
    pages = {
        "https://www.safcodental.com/catalog/gloves": category_html,
        "https://www.safcodental.com/catalog/gloves/nitrile": category_html,
        "https://www.safcodental.com/product/example-glove": product_html,
    }

    def fetch(self, url: str) -> PageRecord:
        return PageRecord(url=url, html=self.pages[url])


class FakeStore:
    def __init__(self):
        self.products = []

    def upsert_products(self, products):
        self.products.extend(products)
        return len(products)

    def record_errors(self, errors):
        return None


def test_graph_completes_with_deterministic_extraction_when_gemini_is_unavailable(tmp_path):
    settings = Settings(
        category_urls=["https://www.safcodental.com/catalog/gloves"],
        output_dir=tmp_path,
        checkpoint_path=tmp_path / "checkpoint.db",
        database_path=tmp_path / "products.db",
        gemini_api_key=None,
        max_pages=4,
        max_products=10,
    )
    store = FakeStore()

    summary = run_crawl(settings, client=FakeClient(), store=store)

    assert summary.products_extracted == 1
    assert summary.products_persisted == 1
    assert summary.failed_urls == 0
    assert store.products[0].sku == "EX-42"


def test_graph_respects_max_products_for_listing_records(tmp_path):
    listing_html = """
    <script type="application/ld+json">
    {"@type":"ItemList","itemListElement":[
      {"item":{"@type":"Product","name":"One","sku":"ONE","url":"/product/one"}},
      {"item":{"@type":"Product","name":"Two","sku":"TWO","url":"/product/two"}}
    ]}
    </script>
    """

    class ListingClient:
        def fetch(self, url):
            return PageRecord(url=url, html=listing_html)

    settings = Settings(
        category_urls=["https://www.safcodental.com/catalog/gloves"],
        output_dir=tmp_path,
        checkpoint_path=tmp_path / "checkpoint.db",
        database_path=tmp_path / "products.db",
        max_products=1,
    )
    store = FakeStore()

    summary = run_crawl(settings, client=ListingClient(), store=store)

    assert summary.products_extracted == 1
    assert len(store.products) == 1


def test_graph_checkpoint_state_keeps_page_metadata_without_html(tmp_path):
    settings = Settings(
        category_urls=["https://www.safcodental.com/catalog/gloves"],
        output_dir=tmp_path,
        checkpoint_path=tmp_path / "checkpoint.db",
        database_path=tmp_path / "products.db",
        max_pages=1,
        max_products=1,
    )
    graph = build_graph(settings, FakeStore(), FakeClient(), MemorySaver())

    result = graph.invoke(
        {"category_urls": settings.category_urls, "errors": [], "stats": {}},
        config={"configurable": {"thread_id": "metadata-test"}},
    )

    assert result["pages"]
    assert "html" not in result["pages"][0]


def test_graph_allocates_product_limit_across_seed_categories(tmp_path):
    pages = {
        "https://www.safcodental.com/catalog/gloves": """
        <script type="application/ld+json">
        {"@type":"ItemList","itemListElement":[
          {"item":{"@type":"Product","name":"Glove","sku":"GLOVE","url":"/product/glove"}}
          ,{"item":{"@type":"Product","name":"Glove Two","sku":"GLOVE-2","url":"/product/glove-2"}}
        ]}
        </script>
        """,
        "https://www.safcodental.com/catalog/sutures-surgical-products": """
        <script type="application/ld+json">
        {"@type":"ItemList","itemListElement":[
          {"item":{"@type":"Product","name":"Suture","sku":"SUTURE","url":"/product/suture"}}
          ,{"item":{"@type":"Product","name":"Suture Two","sku":"SUTURE-2","url":"/product/suture-2"}}
        ]}
        </script>
        """,
    }

    class TwoCategoryClient:
        def fetch(self, url):
            return PageRecord(url=url, html=pages[url])

    settings = Settings(
        category_urls=list(pages),
        output_dir=tmp_path,
        checkpoint_path=tmp_path / "checkpoint.db",
        database_path=tmp_path / "products.db",
        max_products=3,
    )
    store = FakeStore()

    summary = run_crawl(settings, client=TwoCategoryClient(), store=store)

    assert summary.products_extracted == 3
    assert {product.sku for product in store.products} == {"GLOVE", "GLOVE-2", "SUTURE"}
