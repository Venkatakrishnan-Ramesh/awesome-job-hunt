"""Polite cached HTTP GET (stdlib only)."""
from __future__ import annotations

import hashlib
import time
import urllib.request
from pathlib import Path

CACHE_DIR = Path.home() / ".cache" / "founder-scout"
USER_AGENT = "founder-scout/0.1 (personal job search)"
MIN_INTERVAL_S = 1.0
DEFAULT_CACHE_HOURS = 72

_last_request = 0.0


def _cache_path(url: str) -> Path:
    return CACHE_DIR / hashlib.sha256(url.encode()).hexdigest()


def fetch(url: str, cache_hours: float = DEFAULT_CACHE_HOURS, timeout: float = 30) -> str:
    """GET url as text; serve from disk cache when fresh, else rate-limit to 1 req/s."""
    global _last_request
    path = _cache_path(url)
    if path.exists() and time.time() - path.stat().st_mtime < cache_hours * 3600:
        return path.read_text()

    wait = MIN_INTERVAL_S - (time.monotonic() - _last_request)
    if wait > 0:
        time.sleep(wait)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        body = resp.read().decode("utf-8", errors="replace")
    _last_request = time.monotonic()

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path.write_text(body)
    return body
