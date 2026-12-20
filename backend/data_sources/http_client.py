"""Shared HTTP client with retries, rate-limiting, timeouts, disk caching, and metadata logging."""

from __future__ import annotations

import hashlib
import json
import logging
import threading
import time
from pathlib import Path
from typing import Any

import requests

from config import DATA_CACHE_TTL_HOURS, HTTP_MAX_RETRIES, HTTP_TIMEOUT_SECONDS, METADATA_DATA_DIR

LOGGER = logging.getLogger(__name__)
_CACHE_DIR = METADATA_DATA_DIR / "http_cache"
_LOCK = threading.Lock()
_LAST_REQUEST_BY_HOST: dict[str, float] = {}


class ResilientHTTPClient:
    """Thread-safe HTTP client with polite per-host throttling and exponential backoff."""

    def __init__(
        self,
        timeout: int = HTTP_TIMEOUT_SECONDS,
        max_retries: int = HTTP_MAX_RETRIES,
        min_interval_s: float = 0.25,
        cache_ttl_hours: int = DATA_CACHE_TTL_HOURS,
    ) -> None:
        self.timeout = timeout
        self.max_retries = max_retries
        self.min_interval_s = min_interval_s
        self.cache_ttl_s = max(0, cache_ttl_hours * 3600)
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": "IndiaFloodPredictionGIS/2.0 (Academic Research)"})

    def _throttle(self, url: str) -> None:
        host = url.split("/")[2] if "://" in url else "default"
        with _LOCK:
            last = _LAST_REQUEST_BY_HOST.get(host, 0.0)
            wait = self.min_interval_s - (time.monotonic() - last)
            if wait > 0:
                time.sleep(wait)
            _LAST_REQUEST_BY_HOST[host] = time.monotonic()

    def _cache_path(self, key: str) -> Path:
        _CACHE_DIR.mkdir(parents=True, exist_ok=True)
        digest = hashlib.sha256(key.encode("utf-8")).hexdigest()
        return _CACHE_DIR / f"{digest}.json"

    def get_json(
        self,
        url: str,
        params: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
        use_cache: bool = True,
    ) -> dict[str, Any]:
        cache_key = f"GET:{url}:{json.dumps(params or {}, sort_keys=True)}"
        cpath = self._cache_path(cache_key)
        if use_cache and cpath.is_file() and (time.time() - cpath.stat().st_mtime) < self.cache_ttl_s:
            return json.loads(cpath.read_text(encoding="utf-8"))

        last_err: Exception | None = None
        for attempt in range(1, self.max_retries + 1):
            self._throttle(url)
            try:
                resp = self.session.get(url, params=params, headers=headers, timeout=self.timeout)
                if resp.status_code == 429 or resp.status_code >= 500:
                    retry_after = float(resp.headers.get("Retry-After", min(2 ** attempt, 10)))
                    LOGGER.warning("HTTP %s from %s (attempt %s/%s); sleeping %.1fs", resp.status_code, url, attempt, self.max_retries, retry_after)
                    time.sleep(retry_after)
                    continue
                resp.raise_for_status()
                payload = resp.json()
                if use_cache:
                    cpath.write_text(json.dumps(payload), encoding="utf-8")
                return payload
            except (requests.RequestException, ValueError) as exc:
                last_err = exc
                if attempt < self.max_retries:
                    time.sleep(min(2 ** attempt, 8))
        raise RuntimeError(f"GET {url} failed after {self.max_retries} attempts: {last_err}")

    def post_json(
        self,
        url: str,
        body: dict[str, Any],
        headers: dict[str, str] | None = None,
        use_cache: bool = True,
    ) -> dict[str, Any]:
        cache_key = f"POST:{url}:{json.dumps(body, sort_keys=True)}"
        cpath = self._cache_path(cache_key)
        if use_cache and cpath.is_file() and (time.time() - cpath.stat().st_mtime) < self.cache_ttl_s:
            return json.loads(cpath.read_text(encoding="utf-8"))

        last_err: Exception | None = None
        for attempt in range(1, self.max_retries + 1):
            self._throttle(url)
            try:
                resp = self.session.post(url, json=body, headers=headers, timeout=self.timeout)
                if resp.status_code == 429 or resp.status_code >= 500:
                    retry_after = float(resp.headers.get("Retry-After", min(2 ** attempt, 10)))
                    time.sleep(retry_after)
                    continue
                resp.raise_for_status()
                payload = resp.json()
                if use_cache:
                    cpath.write_text(json.dumps(payload), encoding="utf-8")
                return payload
            except (requests.RequestException, ValueError) as exc:
                last_err = exc
                if attempt < self.max_retries:
                    time.sleep(min(2 ** attempt, 8))
        raise RuntimeError(f"POST {url} failed after {self.max_retries} attempts: {last_err}")

    def head_status(self, url: str) -> tuple[bool, int | None, str | None]:
        try:
            self._throttle(url)
            resp = self.session.head(url, timeout=10, allow_redirects=True)
            return resp.status_code < 400, resp.status_code, None
        except requests.RequestException as exc:
            return False, None, str(exc)


DEFAULT_HTTP_CLIENT = ResilientHTTPClient()
