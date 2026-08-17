from safco_agent.models import ProductRecord
from safco_agent.storage import SQLiteStore
from safco_agent.validation import validate_and_deduplicate


def make_product(sku: str = "EX-42", name: str = "Example Glove") -> ProductRecord:
    return ProductRecord(
        name=name,
        sku=sku,
        url=f"https://www.safcodental.com/product/{sku.lower()}",
        price=12.5,
        specifications={"Color": "Blue"},
    )


def test_sqlite_upsert_is_idempotent_by_sku(tmp_path):
    store = SQLiteStore(tmp_path / "products.db")
    product = make_product(sku="EX-42", name="Example Glove")

    assert store.upsert_products([product]) == 1
    assert store.upsert_products([product.model_copy(update={"price": 13.0})]) == 0
    assert store.get_by_sku("EX-42").price == 13.0


def test_validation_removes_duplicate_skus_and_reports_missing_fields():
    result = validate_and_deduplicate(
        [
            make_product(sku="EX-42"),
            make_product(sku="EX-42", name="Duplicate"),
            ProductRecord(name="Missing SKU", url="https://example.com/product"),
        ]
    )

    assert len(result.products) == 2
    assert result.duplicate_count == 1
    assert result.missing_field_counts["sku"] == 1
