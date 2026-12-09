"""Check that screened filing tables remain visibly unverified."""
from dataclasses import asdict
import unittest
from unittest.mock import patch

import revenue_filing_tool as rf


LAUNCHES = """<table><tr><th>Product</th><th>2025</th><th>2024</th></tr>
<tr><td>Product launches</td><td>5</td><td>3</td></tr>
<tr><td>Product discontinuations</td><td>2</td><td>1</td></tr></table>"""
SALES = """<table><tr><th>Product sales</th><th>2025</th><th>2024</th></tr>
<tr><td>Alpha</td><td>100</td><td>90</td></tr>
<tr><td>Beta</td><td>40</td><td>30</td></tr></table>"""
NO_MATCH = """<table><tr><th>Category</th><th>Count</th></tr>
<tr><td>Facilities</td><td>1</td></tr><tr><td>Sites</td><td>2</td></tr></table>"""
URL = "https://example.org/synthetic"


class FakeClient:
    html = LAUNCHES

    def __init__(self, user_agent=None):
        pass

    def resolve_company(self, query):
        return rf.Company(query=query, name="Fixture", ticker="FIX", cik="0000000001", source="fixture")

    def latest_filing(self, company, forms, fiscal_year):
        return rf.Filing(cik=company.cik, company_name=company.name, ticker=company.ticker,
                         form="10-K", accession="0000000001-25-000001", filed="2025-02-01",
                         fiscal_year="2024", primary_document="fixture.htm", source_url=URL)

    def fetch_filing_html(self, filing):
        return self.html

    def company_facts(self, company):
        raise RuntimeError("synthetic unavailable")


def lookup(html):
    FakeClient.html = html
    with patch.object(rf, "SecClient", FakeClient):
        return rf.run_lookup("FIX")


class CandidateReviewTests(unittest.TestCase):
    def test_nonrevenue_candidate_retains_score_and_is_unverified(self):
        candidates = rf.extract_candidate_tables(LAUNCHES, URL)
        self.assertEqual(len(candidates), 1)
        row = asdict(candidates[0])
        self.assertEqual(row["score"], 9)
        self.assertEqual(row["evidence_tier"], "A")
        self.assertEqual(row["screening_status"], "unverified_candidate")
        self.assertEqual(row["data"][0]["Product"], "Product launches")
        self.assertEqual(row["source_url"], URL)

    def test_revenue_candidate_also_requires_review(self):
        candidates = rf.extract_candidate_tables(SALES, URL)
        self.assertEqual(len(candidates), 1)
        self.assertGreaterEqual(candidates[0].score, 6)
        self.assertEqual(candidates[0].screening_status, "unverified_candidate")
        self.assertEqual(candidates[0].data[0]["2025"], "100")

    def test_lookup_policy_and_markdown_distinguish_source_from_content(self):
        result = lookup(LAUNCHES)
        note = result["source_policy"]["review_note"]
        self.assertIn("not verification of a table or its values", note)
        self.assertIn("may not be revenue tables", note)
        self.assertIn("units, scope, and footnotes", note)
        self.assertEqual(result["candidate_product_revenue_tables"][0]["screening_status"], "unverified_candidate")
        markdown = rf.render_lookup_markdown(result)
        self.assertIn(note, markdown)
        self.assertIn("Screening status: unverified_candidate", markdown)
        self.assertIn("Product launches", markdown)
        self.assertIn("Evidence tier: A", markdown)

    def test_empty_results_and_legacy_constructor_and_markdown(self):
        result = lookup(NO_MATCH)
        self.assertEqual(result["candidate_product_revenue_tables"], [])
        markdown = rf.render_lookup_markdown(result)
        self.assertIn("No candidate product revenue table found", markdown)
        self.assertIn("may not be revenue tables", markdown)
        legacy = rf.CandidateTable(1, 9, 2, 3, "reason", URL, "A", [])
        row = asdict(legacy)
        self.assertEqual(row.pop("screening_status"), "unverified_candidate")
        result["candidate_product_revenue_tables"] = [row]
        self.assertIn("Screening status: unverified_candidate", rf.render_lookup_markdown(result))


if __name__ == "__main__":
    unittest.main()
