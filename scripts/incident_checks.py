#!/usr/bin/env python3
"""Support tooling for the CloudOps incident tracker API.

Two jobs, standard library only:

1. Validate an incident payload before submitting it, using the same
   limits as the API models (title required, max 120 chars; description
   max 1000 chars) plus the priority and status values the web UI offers.
   The API itself only enforces presence and length, so this catches bad
   priority/status values before they become messy incident data.

2. Smoke-test a running API: GET /healthz and GET /api/incidents.

Usage:
    python3 scripts/incident_checks.py validate incident.json
    python3 scripts/incident_checks.py smoke --base-url http://localhost:5000

Exit code is 0 on success and 1 on a validation or smoke failure.
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Callable
from urllib.parse import urlparse

PRIORITIES = ("Low", "Medium", "High", "Critical")
STATUSES = ("Open", "In Progress", "Resolved", "Closed")
TITLE_MAX = 120
DESCRIPTION_MAX = 1000

Opener = Callable[[str, float], "tuple[int, bytes]"]


def validate_incident(payload: object, *, require_status: bool = False) -> list[str]:
    """Return a list of human-readable problems; empty means valid."""
    if not isinstance(payload, dict):
        return ["payload must be a JSON object"]
    problems: list[str] = []

    title = payload.get("title")
    if not isinstance(title, str) or not title.strip():
        problems.append("title is required and must be non-empty text")
    elif len(title.strip()) > TITLE_MAX:
        problems.append(f"title must be at most {TITLE_MAX} characters")

    description = payload.get("description")
    if description is not None:
        if not isinstance(description, str):
            problems.append("description must be text or null")
        elif len(description) > DESCRIPTION_MAX:
            problems.append(
                f"description must be at most {DESCRIPTION_MAX} characters"
            )

    priority = payload.get("priority", "Medium")
    if priority not in PRIORITIES:
        problems.append(
            f"priority must be one of {', '.join(PRIORITIES)}; got {priority!r}"
        )

    if require_status or "status" in payload:
        status = payload.get("status")
        if status not in STATUSES:
            problems.append(
                f"status must be one of {', '.join(STATUSES)}; got {status!r}"
            )
    return problems


def default_opener(url: str, timeout: float) -> tuple[int, bytes]:
    request = urllib.request.Request(url, headers={"Accept": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.read()


def smoke_checks(
    base_url: str, opener: Opener = default_opener, timeout: float = 5.0
) -> list[tuple[str, bool, str]]:
    parsed = urlparse(base_url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError(f"base URL must look like http://host:port, got {base_url!r}")
    base = base_url.rstrip("/")
    results: list[tuple[str, bool, str]] = []

    for name, path in (("health", "/healthz"), ("incident list", "/api/incidents")):
        url = base + path
        try:
            status, body = opener(url, timeout)
        except (urllib.error.URLError, OSError, TimeoutError) as error:
            results.append((name, False, f"{url} request failed: {error}"))
            continue
        if status != 200:
            results.append((name, False, f"{url} expected HTTP 200, got {status}"))
            continue
        try:
            payload = json.loads(body.decode("utf-8")) if body else None
        except (UnicodeDecodeError, json.JSONDecodeError):
            results.append((name, False, f"{url} did not return valid JSON"))
            continue
        if name == "health" and not (
            isinstance(payload, dict) and payload.get("status") == "healthy"
        ):
            results.append((name, False, f"{url} did not report status=healthy"))
        elif name == "incident list" and not isinstance(payload, list):
            results.append((name, False, f"{url} did not return a JSON list"))
        else:
            results.append((name, True, f"{url} HTTP 200"))
    return results


def main(argv: list[str] | None = None, opener: Opener = default_opener) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)

    validate_parser = sub.add_parser("validate", help="Validate an incident JSON file")
    validate_parser.add_argument("file", type=Path, help="Path to a JSON payload file")
    validate_parser.add_argument(
        "--require-status",
        action="store_true",
        help="Also require a valid status (use for update payloads)",
    )

    smoke_parser = sub.add_parser("smoke", help="Smoke-test a running API")
    smoke_parser.add_argument("--base-url", default="http://localhost:5000")
    smoke_parser.add_argument("--timeout", type=float, default=5.0)

    args = parser.parse_args(argv)

    if args.command == "validate":
        try:
            payload = json.loads(args.file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            print(f"ERROR: cannot read payload: {error}", file=sys.stderr)
            return 2
        problems = validate_incident(payload, require_status=args.require_status)
        if problems:
            for problem in problems:
                print(f"INVALID: {problem}")
            return 1
        print("Payload is valid.")
        return 0

    try:
        results = smoke_checks(args.base_url, opener=opener, timeout=args.timeout)
    except ValueError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2
    for name, ok, detail in results:
        print(f"{'PASS' if ok else 'FAIL'}  {name:<14} {detail}")
    return 0 if all(ok for _, ok, _ in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
