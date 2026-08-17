from safco_agent.models import ProductRecord
from safco_agent.normalization import normalize_product


def test_normalize_product_canonicalizes_price_urls_and_brand():
    product = normalize_product(
        {
            "name": "Example Glove",
            "brand": {"name": "Example Brand"},
            "sku": " sku-42 ",
            "url": "/product/example-glove",
            "price": "$12.50",
            "description": "Powder-free exam gloves.",
        },
        ["Dental Exam Gloves"],
    )

    assert isinstance(product, ProductRecord)
    assert product.sku == "SKU-42"
    assert product.brand == "Example Brand"
    assert product.price == 12.50
    assert product.url == "https://www.safcodental.com/product/example-glove"
    assert product.category_hierarchy == ["Dental Exam Gloves"]


def test_normalize_product_preserves_optional_lists_and_raw_data():
    raw = {
        "name": "Example Product",
        "sku": "EX-1",
        "url": "https://www.safcodental.com/product/example",
        "image": "https://www.safcodental.com/image.jpg",
        "specifications": {"Color": "Blue"},
        "alternative_products": ["https://www.safcodental.com/product/other"],
    }

    product = normalize_product(raw, ["Category", "Subcategory"])

    assert product.image_urls == ["https://www.safcodental.com/image.jpg"]
    assert product.specifications == {"Color": "Blue"}
    assert product.alternative_products == [
        "https://www.safcodental.com/product/other"
    ]
    assert product.raw_data == raw
