from __future__ import annotations

import time
from threading import Lock

import httpx
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from .config import Settings
from .models import PageRecord


class ScrapeClient:
    def __init__(self, settings: Settings):
        self.settings = settings
        self._client = httpx.Client(
            timeout=settings.request_timeout_seconds,
            headers={"User-Agent": settings.user_agent},
            follow_redirects=True,
        )
        self._last_request_at = 0.0
        self._rate_lock = Lock()

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> "ScrapeClient":
        return self

    def __exit__(self, *_args: object) -> None:
        self.close()

    def _wait_for_rate_limit(self) -> None:
        with self._rate_lock:
            elapsed = time.monotonic() - self._last_request_at
            remaining = self.settings.rate_limit_seconds - elapsed
            if remaining > 0:
                time.sleep(remaining)
            self._last_request_at = time.monotonic()

    @retry(
        retry=retry_if_exception_type((httpx.RequestError, httpx.HTTPStatusError)),
        wait=wait_exponential(multiplier=0.5, min=0.5, max=8),
        stop=stop_after_attempt(3),
        reraise=True,
    )
    def fetch(self, url: str) -> PageRecord:
        self._wait_for_rate_limit()
        response = self._client.get(url)
        response.raise_for_status()
        return PageRecord(
            url=str(response.url),
            html=response.text,
            status_code=response.status_code,
            content_type=response.headers.get("content-type", "text/html"),
        )
