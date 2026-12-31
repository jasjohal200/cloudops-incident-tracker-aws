"""Unit tests for scripts/incident_checks.py (synthetic data only)."""

import json
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import incident_checks as checks  # noqa: E402

VALID = {
    "title": "Example: API returns 503 on health check",
    "description": "Synthetic example incident for testing.",
    "priority": "High",
}


class ValidateIncidentTests(unittest.TestCase):
    def test_valid_payload_passes(self):
        self.assertEqual(checks.validate_incident(VALID), [])

    def test_missing_or_blank_title_fails(self):
        self.assertTrue(checks.validate_incident({"priority": "Low"}))
        self.assertTrue(checks.validate_incident({"title": "   "}))

    def test_overlong_fields_fail(self):
        payload = dict(VALID, title="x" * 121)
        self.assertTrue(any("title" in p for p in checks.validate_incident(payload)))
        payload = dict(VALID, description="x" * 1001)
        self.assertTrue(
            any("description" in p for p in checks.validate_incident(payload))
        )

    def test_unknown_priority_and_status_fail(self):
        payload = dict(VALID, priority="Urgent-ish")
        self.assertTrue(any("priority" in p for p in checks.validate_incident(payload)))
        payload = dict(VALID, status="Doing stuff")
        self.assertTrue(any("status" in p for p in checks.validate_incident(payload)))

    def test_status_required_only_for_updates(self):
        self.assertEqual(checks.validate_incident(VALID), [])
        problems = checks.validate_incident(VALID, require_status=True)
        self.assertTrue(any("status" in p for p in problems))
        payload = dict(VALID, status="In Progress")
        self.assertEqual(checks.validate_incident(payload, require_status=True), [])

    def test_non_object_payload_fails(self):
        self.assertTrue(checks.validate_incident(["not", "an", "object"]))


def fake_opener(responses):
    def opener(url, timeout):
        for path, (status, payload) in responses.items():
            if url.endswith(path):
                return status, json.dumps(payload).encode("utf-8")
        return 404, b"{}"

    return opener


HEALTHY = {
    "/healthz": (200, {"status": "healthy"}),
    "/api/incidents": (200, []),
}


class SmokeCheckTests(unittest.TestCase):
    def test_healthy_api_passes(self):
        results = checks.smoke_checks(
            "http://localhost:5000/", opener=fake_opener(HEALTHY)
        )
        self.assertTrue(all(ok for _, ok, _ in results), results)

    def test_unhealthy_or_wrong_shape_fails(self):
        responses = dict(HEALTHY)
        responses["/api/incidents"] = (200, {"not": "a list"})
        results = checks.smoke_checks(
            "http://localhost:5000", opener=fake_opener(responses)
        )
        self.assertFalse(results[1][1])

    def test_connection_error_is_a_failure_not_a_crash(self):
        def opener(url, timeout):
            raise urllib.error.URLError("connection refused")

        results = checks.smoke_checks("http://localhost:5000", opener=opener)
        self.assertTrue(all(not ok for _, ok, _ in results))

    def test_bad_base_url_is_rejected(self):
        with self.assertRaises(ValueError):
            checks.smoke_checks("localhost:5000", opener=fake_opener(HEALTHY))


class MainTests(unittest.TestCase):
    def test_validate_command_exit_codes(self):
        with tempfile.TemporaryDirectory() as tmp:
            good = Path(tmp) / "good.json"
            good.write_text(json.dumps(VALID))
            bad = Path(tmp) / "bad.json"
            bad.write_text(json.dumps({"title": "", "priority": "Nope"}))
            self.assertEqual(checks.main(["validate", str(good)]), 0)
            self.assertEqual(checks.main(["validate", str(bad)]), 1)
            self.assertEqual(checks.main(["validate", str(Path(tmp) / "missing.json")]), 2)

    def test_smoke_command_exit_codes(self):
        self.assertEqual(
            checks.main(
                ["smoke", "--base-url", "http://localhost:5000"],
                opener=fake_opener(HEALTHY),
            ),
            0,
        )
        self.assertEqual(
            checks.main(
                ["smoke", "--base-url", "http://localhost:5000"],
                opener=fake_opener({}),
            ),
            1,
        )


if __name__ == "__main__":
    unittest.main()
