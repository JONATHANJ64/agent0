import hashlib
import time
from pathlib import Path
from typing import Optional

import requests


def _cache_path(cache_dir: Path, url: str) -> Path:
    digest = hashlib.sha256(url.encode("utf-8")).hexdigest()
    return cache_dir / f"{digest}.html"


def fetch_html(
    url: str,
    timeout_s: int = 20,
    cache_dir: Optional[Path] = None,
    cache_ttl_s: int = 3600,
) -> str:
    if cache_dir is not None:
        cache_dir.mkdir(parents=True, exist_ok=True)
        cached_path = _cache_path(cache_dir, url)
        if cached_path.exists():
            age_s = time.time() - cached_path.stat().st_mtime
            if age_s <= cache_ttl_s:
                return cached_path.read_text(encoding="utf-8")

    headers = {
        "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) Agent0/0.1",
        "Accept": "text/html,application/xhtml+xml",
    }
    response = requests.get(url, headers=headers, timeout=timeout_s)
    response.raise_for_status()
    html = response.text

    if cache_dir is not None:
        cached_path = _cache_path(cache_dir, url)
        cached_path.write_text(html, encoding="utf-8")

    return html
