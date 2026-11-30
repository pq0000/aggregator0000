"""Offline tests for the gist publish retry/readback path; HTTP is fully mocked."""
from __future__ import annotations

import contextlib
import io
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import validate_checked_output as validator

GIST_ID = "a" * 32
CONTENT = "proxies:\n- name: synthetic\n"
PROOF = {"counts": {"published": 1}}


def run_publish(patch_statuses, read_result):
    """Run publish() with the HTTP layer scripted; return (error, stdout, mocks)."""
    stdout = io.StringIO()
    error = None
    with patch.object(validator, "validate_final", return_value=(CONTENT, PROOF)), \
            patch.object(validator, "_gist_patch", side_effect=list(patch_statuses)) as mock_patch, \
            patch.object(validator, "_gist_read_files", return_value=read_result) as mock_read, \
            patch.dict(os.environ, {"PUSH_TOKEN": "test-token", "GH_TOKEN": ""}), \
            patch("time.sleep", lambda seconds: None), \
            contextlib.redirect_stdout(stdout):
        try:
            validator.publish(Path("output/all.yaml"), Path("evidence.json"), GIST_ID)
        except validator.ValidationError as exc:
            error = str(exc)
    return error, stdout.getvalue(), mock_patch, mock_read


class PublishRetryTests(unittest.TestCase):
    def test_504_then_success_is_verified_by_readback(self):
        error, out, mock_patch, _ = run_publish([504, 200], {"all.yaml": CONTENT})
        self.assertIsNone(error)
        self.assertEqual(mock_patch.call_count, 2)
        self.assertIn("readback=verified", out)
        self.assertIn("attempts=2", out)

    def test_exhausted_504_recovers_when_readback_matches(self):
        error, out, mock_patch, _ = run_publish([504, 504, 504], {"all.yaml": CONTENT})
        self.assertIsNone(error)
        self.assertEqual(mock_patch.call_count, 3)
        self.assertIn("recovered_by_readback=true", out)

    def test_persistent_5xx_with_stale_readback_fails(self):
        error, _, mock_patch, _ = run_publish([503, 503, 503], {"all.yaml": "proxies: []\n"})
        self.assertEqual(error, "gist_publish_http_503")
        self.assertEqual(mock_patch.call_count, 3)

    def test_4xx_fails_immediately_without_retry_or_readback(self):
        error, _, mock_patch, mock_read = run_publish([403], {"all.yaml": CONTENT})
        self.assertEqual(error, "gist_publish_http_403")
        self.assertEqual(mock_patch.call_count, 1)
        mock_read.assert_not_called()

    def test_transport_failure_recovers_when_readback_matches(self):
        error, out, _, _ = run_publish([None, None, None], {"all.yaml": CONTENT})
        self.assertIsNone(error)
        self.assertIn("recovered_by_readback=true", out)

    def test_transport_failure_without_readback_fails(self):
        error, _, _, _ = run_publish([None, None, None], None)
        self.assertEqual(error, "gist_publish_transport_failed")

    def test_accepted_patch_with_mismatched_readback_fails(self):
        error, _, mock_patch, _ = run_publish([200], {"all.yaml": "proxies: []\n"})
        self.assertEqual(error, "gist_publish_readback_mismatch")
        self.assertEqual(mock_patch.call_count, 1)

    def test_unvalidated_output_never_reaches_the_gist(self):
        with patch.object(validator, "validate_final",
                          side_effect=validator.ValidationError("publication_evidence_not_passed")), \
                patch.object(validator, "_gist_patch") as mock_patch, \
                patch.dict(os.environ, {"PUSH_TOKEN": "test-token", "GH_TOKEN": ""}):
            with self.assertRaises(validator.ValidationError):
                validator.publish(Path("output/all.yaml"), Path("evidence.json"), GIST_ID)
        mock_patch.assert_not_called()


if __name__ == "__main__":
    unittest.main()
