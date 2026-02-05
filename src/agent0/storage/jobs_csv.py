import csv
import hashlib
from datetime import datetime
from pathlib import Path
from typing import Dict, List

JOBS_NORMALIZED_FIELDS = [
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

JOBS_RAW_FIELDS = [
    "job_id",
    "company",
    "title",
    "location",
    "source",
    "url",
    "description",
    "fetched_at",
]


def compute_job_id(company: str, title: str, location: str = "", url: str = "") -> str:
    """
    Deterministic id strategy:
    - Prefer url when present (most stable source identifier).
    - Fallback to company + title + location.
    """
    base = (url or "").strip() or "|".join(
        [(company or "").strip(), (title or "").strip(), (location or "").strip()]
    )
    digest = hashlib.sha256(base.encode("utf-8")).hexdigest()[:16]
    slug = (company or "unknown").strip().lower().replace(" ", "-")
    return f"{slug}-{digest}"


def ensure_csv(path: Path, fieldnames: List[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        return
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()


def read_csv_rows(path: Path) -> List[Dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write_csv_rows(path: Path, fieldnames: List[str], rows: List[Dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def upsert_jobs_normalized(
    csv_path: Path,
    jobs: List[Dict[str, str]],
    default_source: str = "",
    default_company: str = "",
    now_iso: str | None = None,
) -> Dict[str, int]:
    ensure_csv(csv_path, JOBS_NORMALIZED_FIELDS)
    existing_rows = read_csv_rows(csv_path)
    by_id = {row.get("job_id", ""): row for row in existing_rows if row.get("job_id")}

    timestamp = now_iso or datetime.now().isoformat(timespec="seconds")
    added = 0
    updated = 0
    unchanged = 0

    for raw in jobs:
        company = (raw.get("company") or default_company or "").strip()
        title = (raw.get("title") or "").strip()
        location = (raw.get("location") or "").strip()
        source = (raw.get("source") or default_source or "").strip()
        url = (raw.get("url") or "").strip()
        description = (raw.get("description") or "").strip()
        detected_role = (raw.get("detected_role") or "").strip()
        confidence_score = (raw.get("confidence_score") or "").strip()
        incoming_job_id = (raw.get("job_id") or "").strip()

        if not company or not title:
            continue

        job_id = incoming_job_id or compute_job_id(
            company=company, title=title, location=location, url=url
        )

        prev = by_id.get(job_id)
        if prev is None:
            by_id[job_id] = {
                "job_id": job_id,
                "company": company,
                "title": title,
                "location": location,
                "source": source,
                "url": url,
                "description": description,
                "detected_role": detected_role,
                "confidence_score": confidence_score,
                "status": "new",
                "created_at": timestamp,
            }
            added += 1
            continue

        candidate = {
            "job_id": job_id,
            "company": company or prev.get("company", ""),
            "title": title or prev.get("title", ""),
            "location": location or prev.get("location", ""),
            "source": source or prev.get("source", ""),
            "url": url or prev.get("url", ""),
            "description": description or prev.get("description", ""),
            "detected_role": detected_role or prev.get("detected_role", ""),
            "confidence_score": confidence_score or prev.get("confidence_score", ""),
            "status": prev.get("status", "new") or "new",
            "created_at": prev.get("created_at", timestamp) or timestamp,
        }

        if candidate == prev:
            unchanged += 1
        else:
            by_id[job_id] = candidate
            updated += 1

    final_rows = list(by_id.values())
    final_rows.sort(key=lambda r: (r.get("created_at", ""), r.get("company", ""), r.get("title", "")))
    write_csv_rows(csv_path, JOBS_NORMALIZED_FIELDS, final_rows)

    return {
        "input_rows": len(jobs),
        "added": added,
        "updated": updated,
        "unchanged": unchanged,
        "total": len(final_rows),
    }

