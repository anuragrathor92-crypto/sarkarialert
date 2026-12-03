import datetime as dt
import io
import csv
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import sheets_sync
from build_site import build_all


class SheetsSyncTests(unittest.TestCase):
    def setUp(self):
        self.now = dt.datetime.fromisoformat("2026-12-03T12:00:00+05:30")

    def test_formula_injection_escaping(self):
        self.assertEqual(sheets_sync.safe_csv_cell("=CMD()"), "'=CMD()")
        self.assertEqual(sheets_sync.safe_csv_cell("+SUM(A1)"), "'+SUM(A1)")
        self.assertEqual(sheets_sync.safe_csv_cell("-1+1"), "'-1+1")
        self.assertEqual(sheets_sync.safe_csv_cell("@IMPORTXML"), "'@IMPORTXML")
        self.assertEqual(sheets_sync.safe_csv_cell("Normal Title\nLine2"), "Normal Title Line2")

    def test_csv_excludes_expired_and_suppresses_scheme_and_pending_apply_urls(self):
        posts = [
            {
                "id": "open-job-1",
                "category": "latest-jobs",
                "title": "=Formula Title",
                "department": "UPSC",
                "verified": True,
                "deadline": "2026-12-31T23:59:00+05:30",
                "applyUrl": "https://upsconline.gov.in/",
                "officialUrl": "https://upsc.gov.in/",
                "applyLinkType": "DIRECT_APPLICATION_FORM",
            },
            {
                "id": "pending-job-2",
                "category": "latest-jobs",
                "title": "Pending Job",
                "department": "RRC",
                "verified": True,
                "deadline": "2026-12-31T23:59:00+05:30",
                "applyUrl": "https://www.rrcnr.org/",
                "applyStatus": "VERIFICATION_PENDING",
                "applyLinkType": "VERIFICATION_PENDING",
            },
            {
                "id": "expired-job-3",
                "category": "latest-jobs",
                "title": "Expired Job",
                "department": "SSC",
                "verified": True,
                "deadline": "2026-11-30T23:59:00+05:30",
                "applyUrl": "https://ssc.gov.in/",
            },
        ]
        schemes = [
            {
                "id": "pm-kisan",
                "category": "yojana",
                "title": "PM-KISAN",
                "department": "MoA",
                "verified": True,
                "applyUrl": "https://pmkisan.gov.in/should-be-stripped",
                "officialUrl": "https://pmkisan.gov.in/",
            }
        ]
        csv_text = sheets_sync.build_sheets_csv(posts, schemes, now=self.now)
        rows = list(csv.DictReader(io.StringIO(csv_text)))
        by_id = {r["ID"]: r for r in rows}

        self.assertIn("open-job-1", by_id)
        self.assertIn("pending-job-2", by_id)
        self.assertIn("pm-kisan", by_id)
        self.assertNotIn("expired-job-3", by_id)
        self.assertEqual(by_id["open-job-1"]["Title"], "'=Formula Title")
        self.assertEqual(by_id["open-job-1"]["Apply_URL"], "https://upsconline.gov.in/")
        self.assertEqual(by_id["pending-job-2"]["Apply_URL"], "")
        self.assertEqual(by_id["pending-job-2"]["Verification_Pending"], "TRUE")
        self.assertEqual(by_id["pm-kisan"]["Apply_URL"], "")

    def test_build_all_generates_sheets_outputs(self):
        files, _, _ = build_all(now=self.now)
        self.assertIn("data/sheets-feed.csv", files)
        self.assertIn("data/sheets-summary.json", files)
        summary = json.loads(files["data/sheets-summary.json"])
        self.assertEqual(summary["schemaVersion"], 1)
        self.assertGreater(summary["activePostsCount"], 50)
        self.assertGreaterEqual(summary["schemesCount"], 67)

    def test_push_webhook_dry_and_mock_post(self):
        with patch.dict(os.environ, {}, clear=True):
            res = sheets_sync.push_to_apps_script()
            self.assertEqual(res["status"], "AWAITING_AUTHORIZATION")

        with tempfile.TemporaryDirectory() as td:
            sp = Path(td) / "summary.json"
            fp = Path(td) / "feed.json"
            sp.write_text(json.dumps({"activePostsCount": 1}), encoding="utf-8")
            fp.write_text(json.dumps({"records": [{"id": "sample"}]}), encoding="utf-8")

            class _FakeResp:
                status = 200
                def __enter__(self): return self
                def __exit__(self, *args): return False

            with patch.dict(os.environ, {
                "GOOGLE_APPS_SCRIPT_WEBHOOK_URL": "https://script.google.com/macros/s/test/exec",
                "GOOGLE_APPS_SCRIPT_WEBHOOK_SECRET": "sec123",
            }), patch("sheets_sync.urllib.request.urlopen", return_value=_FakeResp()) as mock_open:
                res = sheets_sync.push_to_apps_script(sp, fp)
                self.assertEqual(res["status"], "SUBMITTED")
                self.assertEqual(res["pushed"], 1)
                self.assertEqual(mock_open.call_count, 1)

    def test_apps_script_artifacts_valid(self):
        root = Path(__file__).resolve().parents[2]
        gs = (root / "scripts/google_apps_script/Code.gs").read_text(encoding="utf-8")
        manifest = json.loads((root / "scripts/google_apps_script/appsscript.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["timeZone"], "Asia/Kolkata")
        for fn in ("onOpen", "syncFromLiveFeed", "doPost", "installTriggers", "sendClosingSoonDigest"):
            self.assertIn(f"function {fn}", gs)
        self.assertIn("public-search.json", gs)


if __name__ == "__main__":
    unittest.main()
