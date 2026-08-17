from __future__ import annotations

import csv
import json
import sqlite3
from pathlib import Path
from typing import Any

from .models import ProductRecord


class SQLiteStore:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(self.path)
        self.connection.row_factory = sqlite3.Row
        self._create_schema()

    def close(self) -> None:
        self.connection.close()

    def __enter__(self) -> "SQLiteStore":
        return self

    def __exit__(self, *_args: object) -> None:
        self.close()

    def _create_schema(self) -> None:
        self.connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS products (
                product_key TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                brand TEXT,
                sku TEXT,
                category_hierarchy TEXT NOT NULL,
                url TEXT NOT NULL,
                price REAL,
                currency TEXT,
                unit_pack_size TEXT,
                availability TEXT,
                description TEXT,
                specifications TEXT NOT NULL,
                image_urls TEXT NOT NULL,
                alternative_products TEXT NOT NULL,
                source_url TEXT,
                extraction_method TEXT NOT NULL,
                extracted_at TEXT NOT NULL,
                raw_data TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_products_sku ON products(sku);
            CREATE TABLE IF NOT EXISTS crawl_errors (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                url TEXT NOT NULL,
                stage TEXT NOT NULL,
                error_type TEXT NOT NULL,
                message TEXT NOT NULL,
                retry_count INTEGER NOT NULL
            );
            """
        )
        self.connection.commit()

    @staticmethod
    def _key(product: ProductRecord) -> str:
        return f"sku:{product.sku}" if product.sku else f"url:{product.url}"

    def upsert_products(self, products: list[ProductRecord]) -> int:
        inserted = 0
        for product in products:
            key = self._key(product)
            exists = self.connection.execute(
                "SELECT 1 FROM products WHERE product_key = ?", (key,)
            ).fetchone()
            payload = (
                key,
                product.name,
                product.brand,
                product.sku,
                json.dumps(product.category_hierarchy),
                product.url,
                product.price,
                product.currency,
                product.unit_pack_size,
                product.availability,
                product.description,
                json.dumps(product.specifications),
                json.dumps(product.image_urls),
                json.dumps(product.alternative_products),
                product.source_url,
                product.extraction_method,
                product.extracted_at.isoformat(),
                json.dumps(product.raw_data),
            )
            self.connection.execute(
                """
                INSERT INTO products (
                    product_key, name, brand, sku, category_hierarchy, url, price,
                    currency, unit_pack_size, availability, description,
                    specifications, image_urls, alternative_products, source_url,
                    extraction_method, extracted_at, raw_data
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(product_key) DO UPDATE SET
                    name=excluded.name, brand=excluded.brand, sku=excluded.sku,
                    category_hierarchy=excluded.category_hierarchy, url=excluded.url,
                    price=excluded.price, currency=excluded.currency,
                    unit_pack_size=excluded.unit_pack_size,
                    availability=excluded.availability, description=excluded.description,
                    specifications=excluded.specifications, image_urls=excluded.image_urls,
                    alternative_products=excluded.alternative_products,
                    source_url=excluded.source_url, extraction_method=excluded.extraction_method,
                    extracted_at=excluded.extracted_at, raw_data=excluded.raw_data
                """,
                payload,
            )
            inserted += int(exists is None)
        self.connection.commit()
        return inserted

    def record_errors(self, errors: list[dict[str, Any]]) -> None:
        self.connection.executemany(
            """
            INSERT INTO crawl_errors (url, stage, error_type, message, retry_count)
            VALUES (:url, :stage, :error_type, :message, :retry_count)
            """,
            errors,
        )
        self.connection.commit()

    def _row_to_product(self, row: sqlite3.Row) -> ProductRecord:
        return ProductRecord(
            name=row["name"],
            brand=row["brand"],
            sku=row["sku"],
            category_hierarchy=json.loads(row["category_hierarchy"]),
            url=row["url"],
            price=row["price"],
            currency=row["currency"],
            unit_pack_size=row["unit_pack_size"],
            availability=row["availability"],
            description=row["description"],
            specifications=json.loads(row["specifications"]),
            image_urls=json.loads(row["image_urls"]),
            alternative_products=json.loads(row["alternative_products"]),
            source_url=row["source_url"],
            extraction_method=row["extraction_method"],
            extracted_at=row["extracted_at"],
            raw_data=json.loads(row["raw_data"]),
        )

    def get_by_sku(self, sku: str) -> ProductRecord | None:
        row = self.connection.execute(
            "SELECT * FROM products WHERE sku = ?", (sku,)
        ).fetchone()
        return self._row_to_product(row) if row else None

    def all_products(self) -> list[ProductRecord]:
        rows = self.connection.execute(
            "SELECT * FROM products ORDER BY COALESCE(sku, name), url"
        ).fetchall()
        return [self._row_to_product(row) for row in rows]

    def export_json(self, path: str | Path) -> None:
        output = Path(path)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(
            json.dumps(
                [product.model_dump(mode="json") for product in self.all_products()],
                indent=2,
            ),
            encoding="utf-8",
        )

    def export_csv(self, path: str | Path) -> None:
        output = Path(path)
        output.parent.mkdir(parents=True, exist_ok=True)
        fields = [
            "name", "brand", "sku", "category_hierarchy", "url", "price",
            "currency", "unit_pack_size", "availability", "description",
            "specifications", "image_urls", "alternative_products",
            "source_url", "extraction_method", "extracted_at",
        ]
        with output.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields)
            writer.writeheader()
            for product in self.all_products():
                row = product.model_dump(mode="json")
                for field in fields:
                    if isinstance(row.get(field), (list, dict)):
                        row[field] = json.dumps(row[field], ensure_ascii=False)
                writer.writerow({field: row.get(field) for field in fields})
