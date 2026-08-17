from __future__ import annotations

import json
import logging
from typing import Any

try:
    from google import genai
except ImportError:  # pragma: no cover
    genai = None


logger = logging.getLogger(__name__)


class GeminiFallback:
    def __init__(self, api_key: str | None, model: str):
        self.model = model
        self._client = None
        if api_key and genai is not None:
            try:
                self._client = genai.Client(api_key=api_key)
            except Exception as exc:  # pragma: no cover - SDK-specific failure
                logger.warning("Gemini client initialization failed: %s", exc)

    def is_available(self) -> bool:
        return self._client is not None

    def health_check(self) -> tuple[bool, str]:
        if not self.is_available():
            return False, "Gemini is not configured or the SDK is unavailable."
        try:
            chat = self._client.chats.create(model=self.model)
            response = chat.send_message("Reply with the single word OK.")
            text = (response.text or "").strip()
            return True, f"Gemini responded with: {text[:80]}"
        except Exception as exc:
            return False, f"Gemini health check failed: {exc}"

    def extract(self, html: str) -> dict[str, Any] | None:
        if not self.is_available():
            return None
        prompt = """Extract one product from the HTML below. Return only valid JSON with these keys:
name, brand, sku, url, price, currency, unit_pack_size, availability,
description, specifications, image_urls, alternative_products.
Use null for unknown scalar values and [] or {} for unknown collections.

HTML:
""" + html[:80_000]
        try:
            chat = self._client.chats.create(model=self.model)
            response = chat.send_message(prompt)
            text = (response.text or "").strip()
            if text.startswith("```"):
                text = text.strip("`").removeprefix("json").strip()
            value = json.loads(text)
            return value if isinstance(value, dict) else None
        except Exception as exc:
            logger.warning("Gemini extraction fallback failed: %s", exc)
            return None
