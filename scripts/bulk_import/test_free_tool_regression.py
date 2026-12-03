import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import auto_verify
import ai_notice_drafts

class FreeToolRegressionTests(unittest.TestCase):
    def test_full_review_queue_preserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "discovery.json"
            output = Path(tmp) / "review.json"
            source.write_text(json.dumps({"candidates": [{"sourceUrl": "https://example.com/" + str(i)} for i in range(35)]}))
            with patch.object(auto_verify, "DEFAULT_REVIEW_QUEUE", output), patch.object(auto_verify, "build_existing_index", return_value={"sources": set()}):
                report = auto_verify.run_auto_verify(source, now=dt.datetime(2026, 12, 2, tzinfo=dt.timezone.utc))
            self.assertEqual(report["pendingReviewCount"], 35)
            self.assertEqual(len(report["pendingReview"]), 35)
            self.assertEqual(len(report["pendingSample"]), 30)
            self.assertEqual(report["pendingReasonCounts"], {"awaiting_official_structured_notice_extraction": 35})
            self.assertEqual(report["autoApprovedCount"], 0)

    def test_ocr_is_bounded_to_two_pages_and_hindi_english(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            for n in range(1, 4):
                (path / f"ocr-{n}.png").touch()
            with patch.object(ai_notice_drafts.subprocess, "run") as command:
                command.return_value.stdout = b"official text"
                result = ai_notice_drafts.extract_scanned_preview(path / "notice.pdf", path)
                self.assertEqual(command.call_count, 3)
                self.assertIn("2", command.call_args_list[0].args[0])
                self.assertIn("hin+eng", command.call_args_list[1].args[0])
                self.assertEqual(result, "official text\n\nofficial text")

if __name__ == "__main__":
    unittest.main()
