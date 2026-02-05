import csv
from pathlib import Path
from datetime import datetime
from typing import Dict, List

ALLOWED_STATUS = {"new", "reviewed", "applied", "rejected"}

LOCATION_ALLOWLIST = {
    "san diego",
    "los angeles",
    "remote (ca)",
    "remote - ca",
    "hybrid (ca)",
    "hybrid - ca",
}

ROLE_KEYWORDS = {
    "software engineer",
    "backend",
    "platform",
    "infrastructure",
    "devops",
    "cloud",
    "data",
    "analytics",
}

EXPERIENCE_HINTS = {
    "ic",
    "individual contributor",
    "mid",
    "senior",
    "l4",
    "l5",
}

def _read_csv(path: Path) -> tuple[list[str], list[dict]]:
    if not path.exists():
        return ([], [])
    with path.open("r", newline="", encoding="utf-8") as f:
        r = csv.DictReader(f)
        return (r.fieldnames or [], list(r))

def _write_csv(path: Path, fieldnames: list[str], rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)

def is_real_job_url(url: str) -> bool:
    u = (url or "").strip()
    if not u:
        return False
    ul = u.lower()

    # drop obvious non-job pages
    if "jobs/search" in ul:
        return False
    if "/jobs/life-at" in ul or "/jobs/benefits" in ul or "/jobs/university" in ul:
        return False

    # Greenhouse variants:
    # 1) .../jobs/<digits> (allow query params)
    if "/jobs/" in ul:
        tail = ul.split("/jobs/", 1)[1]
        # tail may include digits then '?' or '/'
        digits = "".join(ch for ch in tail if ch.isdigit())
        if len(digits) >= 5:
            return True

    # 2) query param gh_jid=<digits>
    if "gh_jid=" in ul:
        return True

    return False


def passes_location_filter(location: str) -> bool:
    if not location:
        return False
    loc = location.strip().lower()
    if loc in LOCATION_ALLOWLIST:
        return True
    if "remote" in loc and "ca" in loc:
        return True
    if "los angeles" in loc or "san diego" in loc:
        return True
    return False


def passes_role_filter(title: str, description: str = "") -> bool:
    hay = f"{title} {description}".strip().lower()
    return any(k in hay for k in ROLE_KEYWORDS)


def passes_experience_filter(title: str, description: str = "") -> bool:
    hay = f"{title} {description}".strip().lower()
    if any(k in hay for k in EXPERIENCE_HINTS):
        return True
    # Default to allow if no explicit signal; experience filters are noisy.
    return True

def normalize_raw_to_normalized(
    raw_path: Path,
    normalized_path: Path,
) -> dict:
    raw_fields, raw_rows = _read_csv(raw_path)

    # Load existing normalized rows so we preserve status/history if already present
    norm_fields, norm_rows_existing = _read_csv(normalized_path)
    existing_by_job_id = {r.get("job_id"): r for r in norm_rows_existing if r.get("job_id")}

    normalized_fields = [
        "job_id",
        "company",
        "title",
        "location",
        "source",
        "url",
        "description",
        "detected_role",
        "confidence_score",
        "status",
        "created_at",
    ]

    out_by_job_id: Dict[str, dict] = {}

    kept = 0
    dropped = 0
    updated = 0
    added = 0

    for r in raw_rows:
        job_id = (r.get("job_id") or "").strip()
        if not job_id:
            dropped += 1
            continue

        url = (r.get("url") or "").strip()
        if not is_real_job_url(url):
            dropped += 1
            continue

        company = (r.get("company") or "").strip()
        title = (r.get("title") or "").strip()
        location = (r.get("location") or "").strip()
        source = (r.get("source") or "").strip()
        desc = (r.get("description") or "").strip()

        if not passes_location_filter(location):
            dropped += 1
            continue
        if not passes_role_filter(title, desc):
            dropped += 1
            continue
        if not passes_experience_filter(title, desc):
            dropped += 1
            continue

        fetched_at = (r.get("fetched_at") or "").strip()
        created_at = fetched_at if fetched_at else datetime.now().isoformat(timespec="seconds")

        # if already exists in normalized, keep its status
        existing = existing_by_job_id.get(job_id)
        status = "new"
        if existing:
            s = (existing.get("status") or "").strip()
            status = s if s in ALLOWED_STATUS else "new"

        row = {
            "job_id": job_id,
            "company": company,
            "title": title,
            "location": location,
            "source": source,
            "url": url,
            "description": desc,
            "detected_role": "",
            "confidence_score": "",
            "status": status,
            "created_at": existing.get("created_at") if existing and existing.get("created_at") else created_at,
        }

        # dedupe: keep first seen; if later row has description and earlier doesn't, upgrade
        prev = out_by_job_id.get(job_id)
        if prev is None:
            out_by_job_id[job_id] = row
            kept += 1
        else:
            if (not prev.get("description")) and row.get("description"):
                prev["description"] = row["description"]
            kept += 1

    # Merge with existing normalized (preserve anything not overwritten)
    for job_id, r in out_by_job_id.items():
        if job_id in existing_by_job_id:
            # update existing row fields (but keep status/created_at already set above)
            base = existing_by_job_id[job_id]
            base.update(r)
            out_by_job_id[job_id] = base
            updated += 1
        else:
            added += 1

    final_rows = list(out_by_job_id.values())
    final_rows.sort(key=lambda x: (x.get("created_at") or "", x.get("company") or "", x.get("title") or ""))

    _write_csv(normalized_path, normalized_fields, final_rows)

    return {
        "raw_total": len(raw_rows),
        "kept_candidates": kept,
        "dropped": dropped,
        "normalized_total": len(final_rows),
        "added": added,
        "updated": updated,
    }
