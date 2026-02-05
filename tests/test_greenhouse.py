import unittest
from unittest.mock import Mock, patch

from src.agent0.scrapers.greenhouse import is_greenhouse_job_url, parse_greenhouse_board_html
from src.agent0.scrapers.greenhouse import scrape_greenhouse_board


class GreenhouseParserTests(unittest.TestCase):
    def test_is_greenhouse_job_url_filters_non_jobs(self) -> None:
        self.assertTrue(
            is_greenhouse_job_url("https://boards.greenhouse.io/jobs/listing/swe-backend/7654321")
        )
        self.assertTrue(is_greenhouse_job_url("https://boards.greenhouse.io/company?gh_jid=7654321"))
        self.assertFalse(is_greenhouse_job_url("https://boards.greenhouse.io/jobs/search"))
        self.assertFalse(is_greenhouse_job_url("https://boards.greenhouse.io/jobs/life-at"))

    def test_parse_greenhouse_board_html_extracts_and_dedupes(self) -> None:
        html = """
        <html><body>
          <a href="/jobs/search">See open roles</a>
          <div>
            <a href="/jobs/listing/backend-engineer/7654321">Backend Engineer</a>
            <span class="location">Los Angeles, CA</span>
          </div>
          <a href="https://boards.greenhouse.io/jobs/listing/backend-engineer/7654321">Backend Engineer</a>
          <div>
            <a href="/jobs/listing/data-engineer/8765432">Data Engineer</a>
            <span class="location">San Diego, CA</span>
          </div>
        </body></html>
        """
        rows = parse_greenhouse_board_html(
            company="Acme",
            html=html,
            base_url="https://boards.greenhouse.io/acme",
        )

        self.assertEqual(len(rows), 2)
        titles = {r["title"] for r in rows}
        self.assertEqual(titles, {"Backend Engineer", "Data Engineer"})
        self.assertTrue(all(r["source"] == "greenhouse" for r in rows))
        locations = {r["location"] for r in rows}
        self.assertEqual(locations, {"Los Angeles, CA", "San Diego, CA"})

    @patch("src.agent0.scrapers.greenhouse.fetch_html")
    def test_scrape_greenhouse_board_fetches_and_parses(self, mock_fetch: Mock) -> None:
        mock_fetch.return_value = """
        <html><body>
          <a href="/jobs/listing/platform-engineer/9876543">Platform Engineer</a>
        </body></html>
        """

        rows = scrape_greenhouse_board(company="Acme", board_token="acme", timeout_s=5)

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["title"], "Platform Engineer")
        self.assertIn("/jobs/listing/platform-engineer/9876543", rows[0]["url"])


if __name__ == "__main__":
    unittest.main()
