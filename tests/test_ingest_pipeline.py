import csv
import json
import tempfile
import unittest
from pathlib import Path

from src.agent0.pipeline.ingest import ingest_jsonl_to_csv
from src.agent0.storage.jobs_csv import (
    compute_job_id,
    read_csv_rows,
    upsert_jobs_normalized,
    write_csv_rows,
    JOBS_NORMALIZED_FIELDS,
)


class IngestPipelineTests(unittest.TestCase):
    def test_compute_job_id_is_deterministic_and_prefers_url(self) -> None:
        a = compute_job_id(
            company="Stripe",
            title="Backend Engineer",
            location="Remote",
            url="https://boards.greenhouse.io/jobs/listing/backend/12345",
        )
        b = compute_job_id(
            company="Stripe",
            title="Different Title",
            location="Different Location",
            url="https://boards.greenhouse.io/jobs/listing/backend/12345",
        )
        c = compute_job_id(
            company="Stripe",
            title="Backend Engineer",
            location="Remote",
            url="",
        )
        self.assertEqual(a, b)
        self.assertNotEqual(a, c)

    def test_upsert_delta_preserves_created_at_and_status(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "jobs_normalized.csv"
            initial = upsert_jobs_normalized(
                csv_path=csv_path,
                jobs=[
                    {
                        "company": "Stripe",
                        "title": "Platform Engineer",
                        "location": "Remote",
                        "source": "greenhouse",
                        "url": "https://boards.greenhouse.io/jobs/listing/platform/99999",
                        "description": "first",
                    }
                ],
                now_iso="2026-02-05T08:00:00",
            )
            self.assertEqual(initial["added"], 1)
            self.assertEqual(initial["total"], 1)

            rows = read_csv_rows(csv_path)
            rows[0]["status"] = "reviewed"
            write_csv_rows(csv_path, JOBS_NORMALIZED_FIELDS, rows)

            second = upsert_jobs_normalized(
                csv_path=csv_path,
                jobs=[
                    {
                        "company": "Stripe",
                        "title": "Platform Engineer",
                        "location": "Remote",
                        "source": "greenhouse",
                        "url": "https://boards.greenhouse.io/jobs/listing/platform/99999",
                        "description": "updated description",
                    }
                ],
                now_iso="2026-02-06T08:00:00",
            )
            self.assertEqual(second["added"], 0)
            self.assertEqual(second["updated"], 1)
            self.assertEqual(second["total"], 1)

            rows2 = read_csv_rows(csv_path)
            self.assertEqual(rows2[0]["created_at"], "2026-02-05T08:00:00")
            self.assertEqual(rows2[0]["status"], "reviewed")
            self.assertEqual(rows2[0]["description"], "updated description")

    def test_ingest_jsonl_to_csv_applies_defaults(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            jsonl_path = base / "input.jsonl"
            normalized_csv = base / "jobs_normalized.csv"
            raw_csv = base / "jobs_raw.csv"

            with jsonl_path.open("w", encoding="utf-8") as f:
                f.write(
                    json.dumps(
                        {
                            "title": "Backend Engineer",
                            "location": "Los Angeles",
                            "url": "https://boards.greenhouse.io/jobs/listing/backend/123456",
                        }
                    )
                    + "\n"
                )

            report = ingest_jsonl_to_csv(
                jsonl_path=jsonl_path,
                normalized_csv_path=normalized_csv,
                source="greenhouse",
                company="Stripe",
                raw_csv_path=raw_csv,
            )
            self.assertEqual(report["added"], 1)
            self.assertTrue(raw_csv.exists())

            rows = read_csv_rows(normalized_csv)
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["company"], "Stripe")
            self.assertEqual(rows[0]["source"], "greenhouse")
            self.assertEqual(rows[0]["status"], "new")

            with raw_csv.open("r", encoding="utf-8") as rf:
                header = next(csv.reader(rf))
                self.assertIn("job_id", header)
                self.assertIn("fetched_at", header)


if __name__ == "__main__":
    unittest.main()

