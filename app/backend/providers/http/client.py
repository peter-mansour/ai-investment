"""Shared httpx client with retries, timeouts, and User-Agent."""
from __future__ import annotations

import logging
from typing import Any

import httpx

logger = logging.getLogger(__name__)

# Status codes that should be retried
_RETRYABLE = {408, 429, 500, 502, 503, 504}
_NO_RETRY = {400, 401, 403, 404}

DEFAULT_TIMEOUT = httpx.Timeout(connect=10.0, read=30.0, write=30.0, pool=30.0)


def build_client(
    *,
    base_url: str = "",
    headers: dict[str, str] | None = None,
    timeout: httpx.Timeout = DEFAULT_TIMEOUT,
) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        base_url=base_url,
        headers=headers or {},
        timeout=timeout,
        follow_redirects=True,
    )


async def get_json(
    client: httpx.AsyncClient,
    url: str,
    *,
    params: dict[str, Any] | None = None,
    retries: int = 3,
) -> Any:
    """GET a URL, return parsed JSON. Retries on transient errors."""
    last_exc: Exception | None = None
    for attempt in range(retries):
        try:
            resp = await client.get(url, params=params)
            if resp.status_code in _NO_RETRY:
                resp.raise_for_status()
            if resp.status_code in _RETRYABLE:
                import asyncio
                wait = 2 ** attempt
                logger.warning("HTTP %s for %s — retrying in %ss", resp.status_code, url, wait)
                await asyncio.sleep(wait)
                continue
            resp.raise_for_status()
            return resp.json()
        except httpx.HTTPError as exc:
            last_exc = exc
            if attempt < retries - 1:
                import asyncio
                await asyncio.sleep(2 ** attempt)
    raise last_exc or RuntimeError(f"Failed to GET {url}")
