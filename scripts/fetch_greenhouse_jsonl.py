#!/usr/bin/env python3
import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

# Ensure imports work when running as `python scripts/...`.
REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.agent0.scrapers.greenhouse import scrape_greenhouse_board


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Fetch a Greenhouse board and write jobs to JSONL."
    )
    parser.add_argument("--company", required=True, help="Company display name, e.g. Stripe")
    parser.add_argument("--token", required=True, help="Greenhouse board token, e.g. stripe")
    parser.add_argument(
        "--out",
        default=None,
        help="Output JSONL path (default: data/greenhouse_<token>.jsonl)",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=25,
        help="HTTP timeout in seconds (default: 25)",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=0,
        help="Optional max number of rows to write (0 means no limit).",
    )
    args = parser.parse_args()

    out_path = Path(args.out) if args.out else Path("data") / f"greenhouse_{args.token}.jsonl"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    fetched_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    rows = scrape_greenhouse_board(args.company, args.token, timeout_s=args.timeout)
    if args.limit > 0:
        rows = rows[: args.limit]

    with out_path.open("w", encoding="utf-8") as f:
        for row in rows:
            row["fetched_at"] = fetched_at
            f.write(json.dumps(row, ensure_ascii=True) + "\n")

    print(f"Wrote {len(rows)} rows to {out_path}")


if __name__ == "__main__":
    main()
