# Safco Dental Catalog Agent

This repository contains a runnable proof of concept for extracting structured product data from two Safco Dental catalog categories:

- `https://www.safcodental.com/catalog/gloves`
- `https://www.safcodental.com/catalog/sutures-surgical-products`

The prototype uses LangGraph to orchestrate deterministic scraping agents. HTML and JSON-LD parsing are the default path. Gemini is an optional fallback for irregular pages and is never required for the crawler to run.

## Architecture

```text
Configured category URLs
        |
        v
Navigator -> Page classifier -> Product extractor
        |                         |
        +------ raw pages --------+
                                  v
                         Normalizer and validator
                                  |
                                  v
                       SQLite upsert and JSON/CSV export
```

The LangGraph state contains discovered URLs, fetched pages, raw product records, normalized products, errors, and crawl statistics. The graph uses a SQLite checkpoint store so a run has a durable execution record and can be extended with resumable execution.

## Agent responsibilities

- **Navigator:** Fetches configured category pages, discovers subcategories, pagination links, and product URLs, and applies crawl limits.
- **Page classifier:** Identifies category and product pages using URL and structured-data signals.
- **Product extractor:** Reads JSON-LD Product and ItemList data first, then uses targeted HTML selectors for missing fields.
- **Gemini fallback:** Optionally extracts a product from an irregular page when deterministic extraction returns no record.
- **Normalizer:** Converts raw values into a stable Pydantic schema, canonical URLs, decimal prices, and normalized SKUs.
- **Validator and deduplicator:** Reports missing fields and removes duplicates by SKU, falling back to product URL.
- **Persistence exporter:** Upserts records into SQLite and exports JSON and CSV.

## Setup

PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
Copy-Item .env.example .env
```

## Gemini API key

Gemini is optional for a normal Safco crawl. The crawler can use JSON-LD and HTML without it. The local fallback demo needs a working Gemini key.

Open `.env` and add your key:

```env
GOOGLE_GENERATIVE_AI_API_KEY=PASTE_YOUR_GEMINI_KEY_HERE
GEMINI_MODEL=gemini-3.5-flash
```

Do not add a real key to Git or to this README. The `.gitignore` file already ignores `.env`.

You can also set the key for one PowerShell session:

```powershell
$env:GOOGLE_GENERATIVE_AI_API_KEY = "PASTE_YOUR_GEMINI_KEY_HERE"
$env:GEMINI_MODEL = "gemini-3.5-flash"
```

Check the key before running the demo:

```powershell
.venv\Scripts\python.exe -m safco_agent.cli healthcheck-gemini
```

Expected output:

```text
Gemini responded with: OK
```

The crawler works without a Gemini key. Keep secrets in `.env`; do not commit that file.

## Run the Safco crawl

Run a small crawl from both Safco categories:

```powershell
.venv\Scripts\python.exe -m safco_agent.cli crawl --limit 15
```

Expected output on a fresh database:

```text
Crawl finished: 15 persisted, 0 failed URLs, 0 duplicates.
```

If you run the same crawl again, the products already exist in SQLite. The output may show `0 persisted` because that number counts new rows only. The existing products are still upserted.

Export the persisted products:

```powershell
.venv\Scripts\python.exe -m safco_agent.cli export
```

The default output directory is `data/`. It contains the SQLite database, LangGraph checkpoint database, and exported JSON/CSV files.

## Output schema

Each product record contains:

| Field | Type | Description |
| --- | --- | --- |
| `name` | string | Product name |
| `brand` | string or null | Manufacturer or brand |
| `sku` | string or null | SKU, item number, or product code |
| `category_hierarchy` | array | Category path discovered during navigation |
| `url` | string | Canonical product URL |
| `price` | number or null | Publicly visible price |
| `currency` | string or null | Price currency |
| `unit_pack_size` | string or null | Pack or unit information |
| `availability` | string or null | Public stock indicator |
| `description` | string or null | Product description |
| `specifications` | object | Normalized attribute map |
| `image_urls` | array | Product image URLs |
| `alternative_products` | array | Alternative product URLs when available |
| `source_url` | string or null | Page that supplied the record |
| `extraction_method` | string | `json-ld`, `html-fallback`, or `gemini-fallback` |
| `extracted_at` | ISO datetime | Extraction timestamp |
| `raw_data` | object | Original structured extraction payload |

## Reliability and failure handling

- HTTP requests use timeouts, a descriptive user agent, a minimum request interval, and exponential retries.
- A failed page is recorded with its URL, graph stage, exception type, message, and retry count.
- One failed product does not stop the rest of the crawl.
- SQLite upserts are idempotent by SKU and use product URL when SKU is unavailable.
- LangGraph checkpoints are stored in `data/checkpoints.db`.
- Crawl limits prevent accidental full-site crawling during the POC.

## Limitations

- The current extractor is tailored to Safco's current HTML and JSON-LD patterns.
- The POC does not implement browser interaction for every possible JavaScript-only page.
- Product variations may be represented as separate records or as incomplete parent records depending on the source markup.
- Public prices and availability can differ by account, region, or session.
- The Gemini fallback is intentionally conservative and is not used to repair every partial record.

## Production scaling path

1. Store crawl jobs, URL queues, raw pages, and normalized products in managed services.
2. Replace the local SQLite checkpoint with a shared queue and distributed worker execution.
3. Add robots.txt policy checks, domain-specific rate limits, proxy management, and browser workers for JavaScript-heavy pages.
4. Version extraction schemas and selector rules so changes can be rolled out and audited.
5. Add dead-letter queues for repeated failures and scheduled re-crawls based on product change frequency.
6. Move Gemini calls behind a budgeted, observable extraction service with caching and structured-output validation.

## Data-quality monitoring

The crawl summary records fetched pages, discovered products, extracted products, persisted products, duplicate count, failed URLs, and missing-field counts. A production monitor should alert on:

- sudden drops in product count or category coverage;
- SKU uniqueness and URL uniqueness violations;
- missing-field rates above a category-specific threshold;
- price or availability format changes;
- repeated HTTP failures or extraction fallback spikes;
- stale product timestamps.

## Tests

```powershell
.venv\Scripts\python.exe -m pytest -q
```

## Local Gemini fallback demo

The `demo_site/` directory contains a small local website. Its product page has no JSON-LD, `h1`, or standard product selectors. This makes the normal extractor fail and forces the crawler to call Gemini.

The local demo category URL is:

```text
http://127.0.0.1:8765/catalog/demo
```

Start the local site from the repository root:

```powershell
python -m http.server 8765 --directory demo_site
```

In a second terminal:

```powershell
$env:GOOGLE_GENERATIVE_AI_API_KEY = "PASTE_YOUR_GEMINI_KEY_HERE"
$env:GEMINI_MODEL = "gemini-3.5-flash"
$env:SAFCO_CATEGORY_URLS = "http://127.0.0.1:8765/catalog/demo"
$env:SAFCO_OUTPUT_DIR = "data/demo"
.venv\Scripts\python.exe -m safco_agent.cli crawl --limit 1
.venv\Scripts\python.exe -m safco_agent.cli export
```

Expected crawl output:

```text
Crawl finished: 1 persisted, 0 failed URLs, 0 duplicates.
```

View the result:

```powershell
Get-Content data\demo\products.json
```

The result should contain:

```text
sku: DEMO-GLOVE-001
brand: Cranberry
price: 19.99
extraction_method: gemini-fallback
```

This confirms that the page was not handled by JSON-LD or the normal HTML parser. Gemini handled the page and returned structured product data.
