import hashlib
import re
import time
from pathlib import Path
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from src.agent0.scrapers.http import fetch_html

def stable_job_id(company: str, title: str, url: str) -> str:
    h = hashlib.sha256(f"{company}|{title}|{url}".encode("utf-8")).hexdigest()[:16]
    return f"{company.lower().replace(' ', '-')}-{h}"

def is_greenhouse_job_url(url: str) -> bool:
    """
    Accepts common Greenhouse job URLs and excludes known non-job nav links.
    """
    u = (url or "").strip().lower()
    if not u:
        return False

    if "/jobs/search" in u:
        return False
    if "/jobs/life-at" in u or "/jobs/benefits" in u or "/jobs/university" in u:
        return False

    # Legacy pattern: /jobs/<digits>
    if re.search(r"/jobs/\d{5,}", u):
        return True

    # New board pattern: /jobs/listing/<slug>/<digits>
    if re.search(r"/jobs/listing/[^/?#]+/\d{5,}", u):
        return True

    # Some boards use query format with greenhouse job id.
    if "gh_jid=" in u:
        return True

    return False

def _extract_location(anchor) -> str:
    # Try common Greenhouse markup variants.
    parent = anchor.parent
    if parent:
        loc = parent.select_one(".location")
        if loc:
            return " ".join(loc.get_text(" ").split())
        # sometimes location is a sibling span
        sib = anchor.find_next_sibling()
        if sib and sib.name in {"span", "div"} and "location" in (sib.get("class") or []):
            return " ".join(sib.get_text(" ").split())
    return ""


def parse_greenhouse_board_html(company: str, html: str, base_url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    rows = []

    for a in soup.select("a[href]"):
        href = (a.get("href") or "").strip()
        title = " ".join(a.get_text(" ").split())

        if not href or not title or len(title) < 2:
            continue

        if href.startswith("http"):
            full = href
        else:
            full = urljoin(base_url, href)

        if not is_greenhouse_job_url(full):
            continue

        rows.append({
            "job_id": stable_job_id(company, title, full),
            "company": company,
            "title": title,
            "location": _extract_location(a),
            "source": "greenhouse",
            "url": full,
            "description": "",
        })

    seen = set()
    uniq = []
    for r in rows:
        if r["url"] in seen:
            continue
        seen.add(r["url"])
        uniq.append(r)

    return uniq

def scrape_greenhouse_board(
    company: str,
    board_token: str,
    timeout_s: int = 25,
    sleep_s: float = 1.0,
    cache_dir: Path | None = None,
    cache_ttl_s: int = 3600,
) -> list[dict]:
    """
    Supports:
      - https://boards.greenhouse.io/<token>
      - https://job-boards.greenhouse.io/<token>
    """
    board_urls = [
        f"https://boards.greenhouse.io/{board_token}",
        f"https://job-boards.greenhouse.io/{board_token}",
    ]

    html = None
    base = None
    last_exc = None

    for url in board_urls:
        try:
            html = fetch_html(
                url,
                timeout_s=timeout_s,
                cache_dir=cache_dir,
                cache_ttl_s=cache_ttl_s,
            )
            base = url
            break
        except Exception as e:
            last_exc = e

    if html is None:
        raise last_exc

    if sleep_s:
        time.sleep(sleep_s)

    return parse_greenhouse_board_html(company=company, html=html, base_url=base)
