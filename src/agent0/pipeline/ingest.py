import json
from pathlib import Path
from typing import Dict, Iterable, List

from src.agent0.storage.jobs_csv import (
    JOBS_NORMALIZED_FIELDS,
    JOBS_RAW_FIELDS,
    ensure_csv,
    upsert_jobs_normalized,
)


def read_jsonl_rows(jsonl_path: Path) -> List[Dict[str, str]]:
    rows: List[Dict[str, str]] = []
    with jsonl_path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            rows.append(json.loads(line))
    return rows


def ingest_jobs_to_csv(
    jobs: Iterable[Dict[str, str]],
    normalized_csv_path: Path,
    source: str = "",
    company: str = "",
    raw_csv_path: Path | None = None,
) -> Dict[str, int]:
    # Optional minimal raw schema scaffold to mirror design doc structure.
    if raw_csv_path is not None:
        ensure_csv(raw_csv_path, JOBS_RAW_FIELDS)

    ensure_csv(normalized_csv_path, JOBS_NORMALIZED_FIELDS)
    return upsert_jobs_normalized(
        csv_path=normalized_csv_path,
        jobs=list(jobs),
        default_source=source,
        default_company=company,
    )


def ingest_jsonl_to_csv(
    jsonl_path: Path,
    normalized_csv_path: Path,
    source: str = "",
    company: str = "",
    raw_csv_path: Path | None = None,
) -> Dict[str, int]:
    rows = read_jsonl_rows(jsonl_path)
    return ingest_jobs_to_csv(
        jobs=rows,
        normalized_csv_path=normalized_csv_path,
        source=source,
        company=company,
        raw_csv_path=raw_csv_path,
    )

