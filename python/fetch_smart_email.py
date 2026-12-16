#!/usr/bin/env python3
"""Zero-dependency CLI starter for the Smart Email Finder & Verifier Apify Actor.

Usage:
    export APIFY_TOKEN="apify_api_..."
    python3 python/fetch_smart_email.py --contact "Tim,Cook,apple.com"
    python3 python/fetch_smart_email.py --contacts-file contacts.csv --level mx --csv found.csv
    python3 python/fetch_smart_email.py --contact "Tim,Cook,apple.com" --dry-run
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys
from typing import Any, Dict, List, Optional
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ACTOR_ID = "benthepythondev~smart-email-finder-verifier"
API_BASE = "https://api.apify.com/v2"
PRODUCT_URL = "https://apify.com/benthepythondev/smart-email-finder-verifier"
TOKEN_URL = "https://console.apify.com/settings/integrations"

LEVELS = ("format", "mx", "smtp")
MIN_PATTERNS = 1
MAX_PATTERNS = 14
MIN_TIMEOUT = 3
MAX_TIMEOUT = 30

CSV_COLUMNS = [
    "email",
    "first_name",
    "last_name",
    "domain",
    "is_valid_format",
    "has_mx_records",
    "is_verified",
    "is_catch_all",
    "confidence_score",
    "confidence_band",
    "needs_review",
    "verification_method",
    "smtp_code",
    "smtp_message",
    "mx_host",
    "patterns_tried",
    "verification_time_ms",
    "error",
]

DOMAIN_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]*[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]*[a-z0-9])?)+$")


def build_contact(first_name: Any, last_name: Any, domain: Any) -> Dict[str, str]:
    """Validate one contact the way the Actor input schema expects it."""
    first = str(first_name or "").strip()
    last = str(last_name or "").strip()
    clean_domain = str(domain or "").strip().lower().lstrip("@")
    if not first or not last:
        raise ValueError("first_name and last_name are required")
    if not DOMAIN_RE.match(clean_domain):
        raise ValueError(f"invalid domain: {domain!r} (use a plain host such as example.com)")
    return {"first_name": first, "last_name": last, "domain": clean_domain}


def parse_contact_arg(value: str) -> Dict[str, str]:
    parts = [part.strip() for part in str(value or "").split(",")]
    if len(parts) != 3:
        raise ValueError('--contact must be "First,Last,Domain", for example "Tim,Cook,apple.com"')
    return build_contact(*parts)


def _header_indexes(header: List[str]) -> Optional[Dict[str, int]]:
    normalized = [cell.strip().lower().replace(" ", "_") for cell in header]
    aliases = {
        "first_name": ("first_name", "first", "firstname", "given_name"),
        "last_name": ("last_name", "last", "lastname", "surname", "family_name"),
        "domain": ("domain", "company_domain", "website", "company"),
    }
    found: Dict[str, int] = {}
    for key, names in aliases.items():
        for name in names:
            if name in normalized:
                found[key] = normalized.index(name)
                break
    if "domain" in found and ("first_name" in found or "last_name" in found):
        return found
    return None


def parse_contacts_csv(text: str) -> List[Dict[str, str]]:
    rows = list(csv.reader(text.splitlines()))
    rows = [row for row in rows if any(cell.strip() for cell in row)]
    if not rows:
        return []
    indexes = _header_indexes(rows[0])
    data_rows = rows[1:] if indexes else rows
    contacts: List[Dict[str, str]] = []
    for line_number, row in enumerate(data_rows, start=2 if indexes else 1):
        try:
            if indexes:
                first = row[indexes.get("first_name", 0)] if len(row) > indexes.get("first_name", 0) else ""
                last = row[indexes.get("last_name", 1)] if len(row) > indexes.get("last_name", 1) else ""
                domain = row[indexes["domain"]] if len(row) > indexes["domain"] else ""
            else:
                if len(row) < 3:
                    raise ValueError("expected first_name,last_name,domain")
                first, last, domain = row[0], row[1], row[2]
            contacts.append(build_contact(first, last, domain))
        except ValueError as exc:
            raise ValueError(f"contact line {line_number}: {exc}") from exc
    return contacts


def parse_contacts_file(path: str) -> List[Dict[str, str]]:
    with open(path, encoding="utf-8") as handle:
        text = handle.read()
    stripped = text.lstrip()
    if path.lower().endswith(".json") or stripped.startswith("[") or stripped.startswith("{"):
        try:
            payload = json.loads(text)
        except json.JSONDecodeError as exc:
            raise ValueError(f"{path} is not valid JSON: {exc}") from exc
        rows = payload.get("contacts") if isinstance(payload, dict) else payload
        if not isinstance(rows, list):
            raise ValueError(f"{path} must contain a JSON array of contacts")
        contacts = []
        for index, row in enumerate(rows, start=1):
            if not isinstance(row, dict):
                raise ValueError(f"contact {index}: expected an object with first_name, last_name and domain")
            try:
                contacts.append(build_contact(row.get("first_name"), row.get("last_name"), row.get("domain")))
            except ValueError as exc:
                raise ValueError(f"contact {index}: {exc}") from exc
        return contacts
    return parse_contacts_csv(text)


def build_input(
    contacts: List[Dict[str, str]],
    max_patterns: int = 8,
    level: str = "smtp",
    detect_catch_all: bool = True,
    timeout: int = 5,
) -> Dict[str, Any]:
    """Build the Actor input object, keeping only values the input schema accepts."""
    if not contacts:
        raise ValueError("provide at least one contact with --contact or --contacts-file")
    clean_level = str(level or "").strip().lower()
    if clean_level not in LEVELS:
        raise ValueError("level must be format, mx or smtp")
    return {
        "contacts": [build_contact(c.get("first_name"), c.get("last_name"), c.get("domain")) for c in contacts],
        "maxPatternsToTest": max(MIN_PATTERNS, min(MAX_PATTERNS, int(max_patterns))),
        "verificationLevel": clean_level,
        "detectCatchAll": bool(detect_catch_all),
        "timeout": max(MIN_TIMEOUT, min(MAX_TIMEOUT, int(timeout))),
    }


def build_run_url(
    max_charge_usd: Optional[float] = None,
    run_timeout_secs: Optional[int] = None,
    api_base: str = API_BASE,
) -> str:
    params: Dict[str, Any] = {}
    if max_charge_usd is not None:
        params["maxTotalChargeUsd"] = f"{float(max_charge_usd):.4f}"
    if run_timeout_secs is not None:
        params["timeout"] = int(run_timeout_secs)
    query = f"?{urlencode(params)}" if params else ""
    return f"{api_base}/acts/{ACTOR_ID}/run-sync-get-dataset-items{query}"


def _score(value: Any) -> Optional[float]:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def confidence_band(score: Any) -> str:
    """Map the Actor's 0-100 confidence score to a short review bucket."""
    number = _score(score)
    if number is None:
        return "none"
    if number >= 80:
        return "high"
    if number >= 50:
        return "medium"
    return "low"


def needs_review(row: Dict[str, Any]) -> bool:
    """True when an address exists but is not strongly confirmed and safe to send."""
    if not row.get("email"):
        return False
    score = _score(row.get("confidence_score"))
    return (
        row.get("is_verified") is not True
        or bool(row.get("is_catch_all"))
        or score is None
        or score < 80
    )


def normalize_row(row: Dict[str, Any]) -> Dict[str, Any]:
    """Keep every Actor field and add two review fields for triage."""
    out = dict(row)
    out["confidence_band"] = confidence_band(out.get("confidence_score")) if out.get("email") else "none"
    out["needs_review"] = needs_review(out)
    return out


def flatten_row(row: Dict[str, Any]) -> Dict[str, Any]:
    normal = normalize_row(row)
    return {column: normal.get(column) for column in CSV_COLUMNS}


def write_csv(rows: List[Dict[str, Any]], path: str) -> None:
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        for row in rows:
            writer.writerow(flatten_row(row))


def fetch(
    actor_input: Dict[str, Any],
    token: str,
    max_charge_usd: Optional[float] = None,
    run_timeout_secs: Optional[int] = None,
) -> List[Dict[str, Any]]:
    url = build_run_url(max_charge_usd=max_charge_usd, run_timeout_secs=run_timeout_secs)
    body = json.dumps(actor_input).encode("utf-8")
    request = Request(
        url,
        data=body,
        method="POST",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "smart-email-finder-verifier-starter/1.0",
        },
    )
    try:
        with urlopen(request, timeout=900) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:500]
        raise RuntimeError(f"Apify API returned HTTP {exc.code}: {detail}") from exc
    except URLError as exc:
        raise RuntimeError(f"Could not reach the Apify API: {exc.reason}") from exc
    if not isinstance(payload, list):
        raise RuntimeError(f"Unexpected response from the Apify API: {str(payload)[:500]}")
    return payload


def summarize(rows: List[Dict[str, Any]]) -> str:
    if not rows:
        return "0 contact results returned"
    verified = sum(1 for row in rows if row.get("is_verified"))
    review = sum(1 for row in rows if row.get("needs_review"))
    return f"{len(rows)} contact result(s): {verified} verified, {review} need review"


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Find and verify work emails with the Smart Email Finder & Verifier Apify Actor.",
        epilog=f"Actor page: {PRODUCT_URL}",
    )
    parser.add_argument(
        "--contact",
        action="append",
        default=[],
        help='Contact as "First,Last,Domain" (repeatable), for example "Tim,Cook,apple.com"',
    )
    parser.add_argument(
        "--contacts-file",
        default=None,
        help="CSV (first_name,last_name,domain) or JSON array of contacts",
    )
    parser.add_argument("--max-patterns", type=int, default=8, help="Patterns to test per contact (1-14, default 8)")
    parser.add_argument(
        "--level",
        default="smtp",
        help="format (fast), mx (mail server check) or smtp (full mailbox check, default)",
    )
    parser.add_argument("--no-catch-all", action="store_true", help="Skip catch-all domain detection")
    parser.add_argument("--smtp-timeout", type=int, default=5, help="SMTP timeout in seconds (3-30, default 5)")
    parser.add_argument("--min-confidence", type=int, default=None, help="Only print rows with confidence at least this value")
    parser.add_argument("--max-charge", type=float, default=None, help="Apify maxTotalChargeUsd spending cap")
    parser.add_argument("--run-timeout", type=int, default=None, help="Apify run timeout in seconds")
    parser.add_argument("--token", default=None, help="Apify token (default: APIFY_TOKEN environment variable)")
    parser.add_argument("--output", default=None, help="Write the full JSON rows to this file")
    parser.add_argument("--csv", dest="csv_path", default=None, help="Write a flat CSV to this file")
    parser.add_argument("--dry-run", action="store_true", help="Print the request without calling Apify")
    return parser.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    try:
        contacts: List[Dict[str, str]] = []
        if args.contacts_file:
            contacts.extend(parse_contacts_file(args.contacts_file))
        for value in args.contact:
            contacts.append(parse_contact_arg(value))
        payload = build_input(
            contacts,
            max_patterns=args.max_patterns,
            level=args.level,
            detect_catch_all=not args.no_catch_all,
            timeout=args.smtp_timeout,
        )
    except (OSError, ValueError) as exc:
        print(f"Input error: {exc}", file=sys.stderr)
        return 2
    url = build_run_url(max_charge_usd=args.max_charge, run_timeout_secs=args.run_timeout)
    if args.dry_run:
        print(json.dumps({"url": url, "input": payload}, indent=2))
        return 0
    token = args.token or os.environ.get("APIFY_TOKEN", "")
    if not token:
        print(f"Missing APIFY_TOKEN. Get a free token at {TOKEN_URL} and export APIFY_TOKEN.", file=sys.stderr)
        return 2
    try:
        rows = fetch(payload, token, max_charge_usd=args.max_charge, run_timeout_secs=args.run_timeout)
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    normalized = [normalize_row(row) for row in rows]
    if args.min_confidence is not None:
        normalized = [
            row for row in normalized
            if _score(row.get("confidence_score")) is not None and _score(row.get("confidence_score")) >= args.min_confidence
        ]
    if args.output:
        with open(args.output, "w", encoding="utf-8") as handle:
            json.dump(normalized, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
    if args.csv_path:
        write_csv(normalized, args.csv_path)
    if args.output or args.csv_path:
        print(summarize(normalized), file=sys.stderr)
        if args.output:
            print(f"JSON: {args.output}", file=sys.stderr)
        if args.csv_path:
            print(f"CSV: {args.csv_path}", file=sys.stderr)
    else:
        print(json.dumps(normalized, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
