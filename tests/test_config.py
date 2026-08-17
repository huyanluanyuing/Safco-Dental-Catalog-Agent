from safco_agent.config import Settings


def test_settings_use_safe_defaults_when_optional_values_are_missing(monkeypatch):
    monkeypatch.setenv("GEMINI_MODEL", "")
    settings = Settings.from_env()

    assert settings.request_timeout_seconds == 30
    assert settings.rate_limit_seconds >= 0.1
    assert settings.gemini_model == "gemini-2.0-flash"


def test_settings_parse_category_urls_and_limits(monkeypatch):
    monkeypatch.setenv("SAFCO_MAX_PAGES", "4")
    monkeypatch.setenv("SAFCO_MAX_PRODUCTS", "12")
    monkeypatch.setenv("SAFCO_CATEGORY_URLS", "https://example.com/a, https://example.com/b")

    settings = Settings.from_env()

    assert settings.max_pages == 4
    assert settings.max_products == 12
    assert settings.category_urls == ["https://example.com/a", "https://example.com/b"]
