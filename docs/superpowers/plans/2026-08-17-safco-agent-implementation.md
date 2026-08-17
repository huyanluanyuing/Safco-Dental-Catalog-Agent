# Safco Product Catalog Agent Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a runnable Python and LangGraph prototype that discovers, extracts, normalizes, validates, persists, and exports products from Safco Dental's gloves and sutures categories.

**Architecture:** A deterministic HTTP/HTML/JSON-LD scraper will provide the primary extraction path. LangGraph will orchestrate navigation, page classification, extraction, validation, persistence, and recovery through a typed state object. Gemini will be an optional extraction fallback and health-checked without blocking the deterministic workflow.

**Tech Stack:** Python 3.11+, `.venv`, LangGraph, Pydantic, httpx, BeautifulSoup/lxml, tenacity, SQLite, pytest, python-dotenv, optional Google Gemini API.

## Global Constraints

- All README, source comments, CLI text, and project documentation must be written in English.
- The default workflow must run without an LLM API key.
- Gemini may only be used as an optional fallback for irregular page extraction or an explicit health check.
- Requests must use timeouts, a configurable user agent, rate limiting, retries, and bounded crawl limits.
- Re-running a crawl must be idempotent by SKU, with product URL as the fallback identity.
- Raw source pages and extraction errors must be retained enough to debug failed records.
- The prototype targets these two configured category URLs: `https://www.safcodental.com/catalog/gloves` and `https://www.safcodental.com/catalog/sutures-surgical-products`.
- The deliverable must include runnable setup instructions, sample JSON/CSV output, a SQLite database, limitations, and production-scaling notes.

---

### Task 1: Project bootstrap and configuration

**Files:**
- Create: `pyproject.toml`
- Create: `.gitignore`
- Create: `.env.example`
- Create: `src/safco_agent/__init__.py`
- Create: `src/safco_agent/config.py`
- Create: `tests/test_config.py`

**Interfaces:**
- Produces `Settings.from_env() -> Settings` with target categories, request settings, output paths, optional Gemini settings, and crawl limits.

- [ ] **Step 1: Write the failing test**

```python
def test_settings_use_safe_defaults_when_optional_values_are_missing(monkeypatch):
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    settings = Settings.from_env()
    assert settings.request_timeout_seconds == 30
    assert settings.rate_limit_seconds >= 0.1
    assert settings.gemini_model == "gemini-2.0-flash"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv\Scripts\python.exe -m pytest tests/test_config.py -q`
Expected: FAIL because `safco_agent.config` does not exist.

- [ ] **Step 3: Write minimal implementation**

Define a frozen `Settings` dataclass, load `.env` with `python-dotenv`, parse integer/float environment values, default the two category URLs, and expose `GOOGLE_GENERATIVE_AI_API_KEY` without logging its value.

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv\Scripts\python.exe -m pytest tests/test_config.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add pyproject.toml .gitignore .env.example src/safco_agent tests/test_config.py
git commit -m "chore: bootstrap Safco scraper project"
```

### Task 2: Domain models and normalization

**Files:**
- Create: `src/safco_agent/models.py`
- Create: `src/safco_agent/normalization.py`
- Create: `tests/test_normalization.py`

**Interfaces:**
- Produces `ProductRecord`, `PageRecord`, `CrawlError`, and `CrawlStats` Pydantic models.
- Produces `normalize_product(raw: dict, category_path: list[str]) -> ProductRecord`.

- [ ] **Step 1: Write the failing test**

```python
def test_normalize_product_canonicalizes_price_urls_and_pack_size():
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
    assert product.sku == "SKU-42"
    assert product.price == 12.50
    assert product.url == "https://www.safcodental.com/product/example-glove"
    assert product.category_hierarchy == ["Dental Exam Gloves"]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv\Scripts\python.exe -m pytest tests/test_normalization.py -q`
Expected: FAIL because the models and normalizer do not exist.

- [ ] **Step 3: Write minimal implementation**

Implement explicit optional fields for name, brand, SKU, category hierarchy, URL, price, currency, unit/pack size, availability, description, specifications, image URLs, alternative products, source URL, extracted timestamp, and extraction method. Normalize whitespace, absolute URLs, decimal prices, and SKU casing while preserving raw source data in `raw_data`.

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv\Scripts\python.exe -m pytest tests/test_normalization.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/safco_agent/models.py src/safco_agent/normalization.py tests/test_normalization.py
git commit -m "feat: add product schema and normalization"
```

### Task 3: HTTP client, retry, rate limiting, and page discovery

**Files:**
- Create: `src/safco_agent/http_client.py`
- Create: `src/safco_agent/discovery.py`
- Create: `tests/test_discovery.py`
- Create: `tests/fixtures/category_gloves.html`

**Interfaces:**
- Produces `ScrapeClient.fetch(url) -> PageRecord`.
- Produces `discover_links(page: PageRecord) -> DiscoveryResult` with category URLs, product URLs, and next-page URLs.

- [ ] **Step 1: Write the failing test**

```python
def test_discover_links_finds_product_links_and_deduplicates_urls():
    result = discover_links(PageRecord(url="https://www.safcodental.com/catalog/gloves", html=fixture_html))
    assert result.product_urls == ["https://www.safcodental.com/product/example-glove"]
    assert result.category_urls == ["https://www.safcodental.com/catalog/gloves/nitrile"]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv\Scripts\python.exe -m pytest tests/test_discovery.py -q`
Expected: FAIL because discovery functions do not exist.

- [ ] **Step 3: Write minimal implementation**

Use `httpx.Client` with a 30-second timeout, a descriptive user agent, bounded retries through `tenacity`, and a minimum interval between requests. Parse canonical links and Safco product URLs, retain same-domain category links, detect pagination controls, and avoid revisiting normalized URLs.

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv\Scripts\python.exe -m pytest tests/test_discovery.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/safco_agent/http_client.py src/safco_agent/discovery.py tests/test_discovery.py tests/fixtures/category_gloves.html
git commit -m "feat: add resilient page fetching and link discovery"
```

### Task 4: Page classification and deterministic product extraction

**Files:**
- Create: `src/safco_agent/classifier.py`
- Create: `src/safco_agent/extractor.py`
- Create: `tests/test_extractor.py`
- Create: `tests/fixtures/product_example.html`

**Interfaces:**
- Produces `classify_page(page: PageRecord) -> PageType`.
- Produces `extract_products(page: PageRecord) -> list[dict]`.

- [ ] **Step 1: Write the failing test**

```python
def test_extract_products_reads_product_json_ld():
    products = extract_products(PageRecord(url="https://www.safcodental.com/product/example-glove", html=fixture_html))
    assert products[0]["name"] == "Example Glove"
    assert products[0]["brand"]["name"] == "Example Brand"
    assert products[0]["sku"] == "EX-42"
    assert products[0]["offers"]["price"] == "12.50"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv\Scripts\python.exe -m pytest tests/test_extractor.py -q`
Expected: FAIL because extraction functions do not exist.

- [ ] **Step 3: Write minimal implementation**

Parse JSON-LD `Product` and `ItemList` objects first, then use targeted HTML selectors for fields missing from structured data. Support list-valued images, nested brands, offers, availability, descriptions, specifications, and alternative product links. Return a partial record rather than failing the whole page when optional fields are absent.

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv\Scripts\python.exe -m pytest tests/test_extractor.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/safco_agent/classifier.py src/safco_agent/extractor.py tests/test_extractor.py tests/fixtures/product_example.html
git commit -m "feat: extract structured Safco product data"
```

### Task 5: Validation, deduplication, and SQLite persistence

**Files:**
- Create: `src/safco_agent/validation.py`
- Create: `src/safco_agent/storage.py`
- Create: `tests/test_storage.py`

**Interfaces:**
- Produces `validate_and_deduplicate(products: list[ProductRecord]) -> ValidationResult`.
- Produces `SQLiteStore.upsert_products(products: list[ProductRecord]) -> int`.
- Produces `SQLiteStore.export_json(path)` and `SQLiteStore.export_csv(path)`.

- [ ] **Step 1: Write the failing test**

```python
def test_sqlite_upsert_is_idempotent_by_sku(tmp_path):
    store = SQLiteStore(tmp_path / "products.db")
    product = make_product(sku="EX-42", name="Example Glove")
    assert store.upsert_products([product]) == 1
    assert store.upsert_products([product.model_copy(update={"price": 13.0})]) == 0
    assert store.get_by_sku("EX-42").price == 13.0
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv\Scripts\python.exe -m pytest tests/test_storage.py -q`
Expected: FAIL because the store does not exist.

- [ ] **Step 3: Write minimal implementation**

Create SQLite tables for products, crawl runs, pages, and errors. Use SKU as the primary identity with URL fallback, store JSON columns for specifications/images/raw data, and implement upsert plus deterministic JSON/CSV exports. Validation must report missing SKU/name/URL, duplicate counts, and field completeness.

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv\Scripts\python.exe -m pytest tests/test_storage.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/safco_agent/validation.py src/safco_agent/storage.py tests/test_storage.py
git commit -m "feat: persist validated products and exports"
```

### Task 6: LangGraph workflow, checkpointing, and Gemini fallback

**Files:**
- Create: `src/safco_agent/state.py`
- Create: `src/safco_agent/gemini.py`
- Create: `src/safco_agent/graph.py`
- Create: `tests/test_graph.py`

**Interfaces:**
- Produces `build_graph(settings, store) -> CompiledStateGraph`.
- Produces `run_crawl(settings) -> CrawlSummary`.
- Produces `GeminiFallback.is_available() -> bool` and `GeminiFallback.extract(page) -> dict | None`.

- [ ] **Step 1: Write the failing test**

```python
def test_graph_completes_with_deterministic_extraction_when_gemini_is_unavailable(tmp_path):
    summary = run_crawl(test_settings(tmp_path, gemini_api_key=None), store=FakeStore())
    assert summary.products_extracted >= 1
    assert summary.failed_urls == 0
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv\Scripts\python.exe -m pytest tests/test_graph.py -q`
Expected: FAIL because the graph does not exist.

- [ ] **Step 3: Write minimal implementation**

Build a graph with nodes `discover`, `classify`, `extract`, `normalize`, `validate`, `persist`, and `finish`. Use a SQLite-backed LangGraph checkpointer or an equivalent local checkpoint file keyed by crawl run. Configure bounded loops and error edges. Implement Gemini health testing with the configured `GEMINI_MODEL`; if the API key is absent, the SDK is unavailable, or a request fails, record a warning and continue with deterministic extraction.

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv\Scripts\python.exe -m pytest tests/test_graph.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/safco_agent/state.py src/safco_agent/gemini.py src/safco_agent/graph.py tests/test_graph.py
git commit -m "feat: orchestrate crawl with LangGraph and Gemini fallback"
```

### Task 7: CLI, sample crawl, documentation, and final verification

**Files:**
- Create: `src/safco_agent/cli.py`
- Create: `tests/test_cli.py`
- Create: `README.md`
- Create: `data/sample_products.json`
- Create: `data/sample_products.csv`
- Create: `data/safco.db`
- Create: `output/quality_report.json`

**Interfaces:**
- Provides `python -m safco_agent.cli crawl --limit 15`.
- Provides `python -m safco_agent.cli healthcheck-gemini`.
- Provides `python -m safco_agent.cli export`.

- [ ] **Step 1: Write the failing test**

```python
def test_cli_help_lists_crawl_and_gemini_commands():
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    assert "crawl" in result.stdout
    assert "healthcheck-gemini" in result.stdout
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv\Scripts\python.exe -m pytest tests/test_cli.py -q`
Expected: FAIL because the CLI does not exist.

- [ ] **Step 3: Write minimal implementation**

Implement a small Typer CLI with commands for crawl, Gemini health check, and export. Write an English README covering setup, `.env`, architecture, agent responsibilities, schema, failure handling, limitations, production deployment, and data-quality monitoring. Run the two configured categories with a bounded sample limit, save representative JSON/CSV/SQLite outputs, and generate a quality report.

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv\Scripts\python.exe -m pytest -q`
Expected: PASS.

- [ ] **Step 5: Run integration verification**

Run:

```powershell
.venv\Scripts\python.exe -m safco_agent.cli healthcheck-gemini
.venv\Scripts\python.exe -m safco_agent.cli crawl --limit 15
.venv\Scripts\python.exe -m safco_agent.cli export
```

Expected: the Gemini command reports either a successful health check or a clear English warning; crawl produces products from both configured categories and writes errors without crashing; export creates JSON and CSV files.

- [ ] **Step 6: Commit**

```bash
git add src tests README.md data output
git commit -m "feat: deliver runnable Safco catalog extraction prototype"
```
