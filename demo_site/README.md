# Local Gemini Fallback Demo Site

This site intentionally uses irregular product markup. It has no JSON-LD, no `h1`, and no standard product selectors, so deterministic extraction returns no product and the crawler must use Gemini fallback extraction.

The Gemini API key must be set before running the demo. Add it to the project `.env` file:

```env
GOOGLE_GENERATIVE_AI_API_KEY=PASTE_YOUR_GEMINI_KEY_HERE
GEMINI_MODEL=gemini-3.5-flash
```

Check the key first:

```powershell
.venv\Scripts\python.exe -m safco_agent.cli healthcheck-gemini
```

The expected response is `Gemini responded with: OK`.

Start the server from the repository root:

```powershell
python -m http.server 8765 --directory demo_site
```

Use a second terminal with the project virtual environment active:

```powershell
$env:SAFCO_CATEGORY_URLS = "http://127.0.0.1:8765/catalog/demo"
$env:SAFCO_OUTPUT_DIR = "data/demo"
.venv\Scripts\python.exe -m safco_agent.cli crawl --limit 1
.venv\Scripts\python.exe -m safco_agent.cli export
Get-Content data\demo\products.json
```

Expected output:

```text
Crawl finished: 1 persisted, 0 failed URLs, 0 duplicates.
```

The exported product should have `extraction_method` set to `gemini-fallback` and SKU `DEMO-GLOVE-001`.
