from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

from .models import ProductRecord


@dataclass
class ValidationResult:
    products: list[ProductRecord] = field(default_factory=list)
    duplicate_count: int = 0
    missing_field_counts: dict[str, int] = field(default_factory=dict)


def validate_and_deduplicate(products: list[ProductRecord]) -> ValidationResult:
    seen: set[str] = set()
    unique: list[ProductRecord] = []
    duplicate_count = 0
    missing = Counter()
    for product in products:
        for field in ("name", "sku", "url"):
            value = getattr(product, field)
            if not value:
                missing[field] += 1
        key = f"sku:{product.sku}" if product.sku else f"url:{product.url}"
        if key in seen:
            duplicate_count += 1
            continue
        seen.add(key)
        unique.append(product)
    return ValidationResult(
        products=unique,
        duplicate_count=duplicate_count,
        missing_field_counts=dict(missing),
    )
