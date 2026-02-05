import unittest

from src.agent0.scrapers.indeed import parse_indeed_search_html


class IndeedParserTests(unittest.TestCase):
    def test_parse_indeed_search_html_extracts_jobs(self) -> None:
        html = """
        <html><body>
          <div class="job_seen_beacon">
            <a href="/viewjob?jk=abc123">Backend Engineer</a>
            <span class="companyName">Acme</span>
            <div class="companyLocation">Los Angeles, CA</div>
          </div>
          <div class="job_seen_beacon">
            <a href="/viewjob?jk=def456">Account Executive</a>
            <span class="companyName">OtherCo</span>
            <div class="companyLocation">New York, NY</div>
          </div>
        </body></html>
        """
        rows = parse_indeed_search_html(company_hint="Acme", html=html, base_url="https://www.indeed.com")
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["title"], "Backend Engineer")
        self.assertEqual(rows[0]["company"], "Acme")
        self.assertEqual(rows[0]["location"], "Los Angeles, CA")
        self.assertIn("viewjob?jk=abc123", rows[0]["url"])


if __name__ == "__main__":
    unittest.main()
