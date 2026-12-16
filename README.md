# Smart Email Finder & Verifier Starter: Python and Node.js CLI for SMTP-Validated Work Emails

Run the [Smart Email Finder & Verifier Apify Actor](https://apify.com/benthepythondev/smart-email-finder-verifier) from a terminal with zero third-party dependencies. Give it a first name, last name and company domain; it builds common corporate email patterns, checks MX records, runs an SMTP `RCPT TO` mailbox check where port 25 is open, flags catch-all domains and returns a 0 to 100 confidence score for each contact. Python 3.9+ and Node.js 18+ clients share the same flags.

This starter handles the Apify API call, contact validation, input clamping, a spending cap, dry-run preview, JSON output and flat CSV export. You need a free Apify API token. No email provider login, SMTP credentials or browser are required.

## Quick start

1. Create a free Apify account and copy an API token from [Apify Console - API and Integrations](https://console.apify.com/settings/integrations). The Free plan includes $5 of monthly platform usage.
2. Export the token in your shell:

```bash
export APIFY_TOKEN="apify_api_..."
```

3. Find and verify an email with Python:

```bash
python3 python/fetch_smart_email.py --contact "Tim,Cook,apple.com" --level mx
```

4. Or run the same lookup with Node.js 18+:

```bash
node node/fetch_smart_email.mjs --contact "Tim,Cook,apple.com" --level mx
```

Both commands print a JSON array of contact rows. Add `--csv found.csv` for a spreadsheet file, or `--output found.json` to save the full rows. Batch mode reads a CSV or JSON contact list:

```bash
python3 python/fetch_smart_email.py --contacts-file contacts.csv --max-patterns 8 --max-charge 0.05 --csv found.csv
```

### curl equivalent

```bash
curl -sS -X POST "https://api.apify.com/v2/acts/benthepythondev~smart-email-finder-verifier/run-sync-get-dataset-items?maxTotalChargeUsd=0.05" \
  -H "Authorization: Bearer $APIFY_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"contacts":[{"first_name":"Tim","last_name":"Cook","domain":"apple.com"}],"maxPatternsToTest":8,"verificationLevel":"mx","detectCatchAll":true,"timeout":5}'
```

## What is included

| File | Purpose |
|---|---|
| `python/fetch_smart_email.py` | Zero-dependency Python CLI for `run-sync-get-dataset-items`, with JSON and CSV output |
| `node/fetch_smart_email.mjs` | Zero-dependency Node.js 18+ ESM CLI with the same flags |
| `examples/sample-input.json` | Ready input for two contacts |
| `examples/sample-output.json` | Real rows returned by the live Actor on December 15, 2026 |
| `tests/test_starter.py` | Unit tests for contact parsing, input building, review fields, CSV output and both CLIs in dry-run mode |
| `docs/starter-research.md` | Live pricing, competitor table and verification notes |
| `llms.txt` | Short machine-readable map for coding agents |

## CLI options

| Option | Python | Node.js | Description |
|---|---|---|---|
| Contact | `--contact "Tim,Cook,apple.com"` | `--contact "Tim,Cook,apple.com"` | One contact as `First,Last,Domain`; repeat the flag for more |
| Contact file | `--contacts-file contacts.csv` | `--contacts-file contacts.csv` | CSV with `first_name,last_name,domain` columns, or a JSON array of contact objects |
| Patterns | `--max-patterns 8` | `--max-patterns 8` | Patterns tested per contact, 1 to 14 (default 8) |
| Verification level | `--level smtp` | `--level smtp` | `format` (fast), `mx` (mail server check) or `smtp` (full mailbox check) |
| Catch-all detection | `--no-catch-all` | `--no-catch-all` | Skip the extra catch-all probe (default: enabled) |
| SMTP timeout | `--smtp-timeout 5` | `--smtp-timeout 5` | SMTP connection timeout in seconds, 3 to 30 (default 5) |
| Min confidence | `--min-confidence 50` | `--min-confidence 50` | Print only rows whose confidence score is at least this value |
| Spending cap | `--max-charge 0.05` | `--max-charge 0.05` | Sent as Apify `maxTotalChargeUsd` |
| Run timeout | `--run-timeout 300` | `--run-timeout 300` | Apify run timeout in seconds |
| JSON file | `--output rows.json` | `--output rows.json` | Write full rows to a file |
| CSV file | `--csv rows.csv` | `--csv rows.csv` | Write the flat contact table |
| Dry run | `--dry-run` | `--dry-run` | Print the exact request and input without calling Apify |

Examples:

```bash
# Batch from CSV with a spending cap, saved as CSV
python3 python/fetch_smart_email.py --contacts-file contacts.csv --level smtp \
  --max-patterns 8 --max-charge 0.05 --csv found.csv

# Fast MX-only check for several contacts, keep rows scoring 50 or higher
node node/fetch_smart_email.mjs \
  --contact "Tim,Cook,apple.com" --contact "Satya,Nadella,microsoft.com" \
  --level mx --min-confidence 50 --output found.json

# Check the request without spending anything
python3 python/fetch_smart_email.py --contact "Tim,Cook,apple.com" --dry-run
```

## Output and derived fields

The starter keeps every Actor field and adds two fields for triage:

| Field | Meaning |
|---|---|
| `confidence_band` | `high` at 80 to 100, `medium` at 50 to 79, `low` below 50, or `none` when no email was found |
| `needs_review` | `true` when an email exists but is unverified, catch-all or below 80 confidence; `false` otherwise |

Actor fields on every row: `email`, `first_name`, `last_name`, `domain`, `is_valid_format`, `has_mx_records`, `is_verified`, `is_catch_all`, `confidence_score`, `verification_method`, `smtp_code`, `smtp_message`, `mx_host`, `patterns_tried`, `verification_time_ms`, `error`.

The CSV column order is: `email, first_name, last_name, domain, is_valid_format, has_mx_records, is_verified, is_catch_all, confidence_score, confidence_band, needs_review, verification_method, smtp_code, smtp_message, mx_host, patterns_tried, verification_time_ms, error`.

### What the verification levels return

- **`format`** checks only that the generated address is syntactically valid and returns the most likely pattern with a low confidence score.
- **`mx`** also confirms the domain has mail servers. In a live run on December 15, 2026, `Tim,Cook,apple.com` returned `tim.cook@apple.com` with `verification_method: "mx"`, `is_verified: false`, `confidence_score: 50` and `mx_host: "mx-in.g.apple.com"` in about 3 seconds.
- **`smtp`** tries a live `RCPT TO` mailbox check first. Apify blocks outbound port 25, so on cloud runs the Actor falls back to the best pattern with `is_verified: false`, `verification_method: "pattern_fallback"`, a lower confidence score and an `error` note. A real cloud SMTP-level run on December 15, 2026 returned that fallback for both contacts in about 2 minutes 30 seconds.

## Real output

These rows came from a live run on December 15, 2026 with the default `smtp` level, `maxPatternsToTest: 8`, `detectCatchAll: true` and `timeout: 5` (Apify run `CJbtyE3u7LLUqBnHM`). The starter adds `confidence_band` and `needs_review`.

```json
[
  {
    "email": "tim.cook@apple.com",
    "first_name": "Tim",
    "last_name": "Cook",
    "domain": "apple.com",
    "is_valid_format": true,
    "has_mx_records": true,
    "is_verified": false,
    "is_catch_all": null,
    "confidence_score": 45,
    "verification_method": "pattern_fallback",
    "smtp_code": null,
    "smtp_message": null,
    "mx_host": "mx-in.g.apple.com",
    "patterns_tried": 8,
    "verification_time_ms": 20073,
    "error": "SMTP verification blocked/timeout - using pattern-based guess",
    "confidence_band": "low",
    "needs_review": true
  },
  {
    "email": "satya.nadella@microsoft.com",
    "first_name": "Satya",
    "last_name": "Nadella",
    "domain": "microsoft.com",
    "is_valid_format": true,
    "has_mx_records": true,
    "is_verified": false,
    "is_catch_all": null,
    "confidence_score": 45,
    "verification_method": "pattern_fallback",
    "smtp_code": null,
    "smtp_message": null,
    "mx_host": "microsoft-com.mail.protection.outlook.com",
    "patterns_tried": 8,
    "verification_time_ms": 40047,
    "error": "SMTP verification blocked/timeout - using pattern-based guess",
    "confidence_band": "low",
    "needs_review": true
  }
]
```

## Pricing and limits (verified December 15, 2026)

The live Actor page and Apify API list Pay Per Event pricing: $0.005 per result on the Free plan ($5.00 per 1,000 results), with plan discounts down to $0.0035 per result on Diamond. A one-time Actor Start event costs $0.00005 per GB on Free. Public Store stats on December 15, 2026: 166 total users, 1,077 total runs, 0 reviews and 4 of 4 public runs succeeded in the previous 30 days. Check the [Actor page](https://apify.com/benthepythondev/smart-email-finder-verifier) for current pricing before a large run.

## How this compares (verified December 15, 2026)

| Option | Entry price | Free tier | Verification | Notes |
|---|---|---|---|---|
| **`benthepythondev/smart-email-finder-verifier`** | $0.005 per result ($5 per 1,000) | $5 monthly Apify credit | Format, MX, SMTP with catch-all flag and confidence score | Pays per returned result; no monthly subscription; SMTP falls back when port 25 is blocked |
| [Hunter.io](https://hunter.io/pricing) | $34/mo annual or $49/mo monthly for 2,000 credits | 50 credits/mo | Email Finder and Verifier, 1 credit to find plus 0.5 to verify | GTM Bud's 2026 review notes data staleness complaints and thin small-company coverage |
| [MillionVerifier](https://www.millionverifier.com/) | 50,000 credits for $89 ($0.00178 per credit) | 100 free credits | Bulk verification and catch-all handling | Verification only, no email finder by name and domain; 4.6/5 from 70,000+ businesses per the vendor |
| [ZeroBounce](https://www.zerobounce.net/pricing) | $39 for 2,000 credits or $99/mo for ZeroBounce ONE | 100 monthly validations | Validation, scoring and Email Finder at 20 credits per found email | Strong list cleaning; Email Finder costs 20 credits per successful query |
| [clearpath/email-finder-api](https://apify.com/clearpath/email-finder-api) | $0.005 per start plus $0.008 per pattern tested | Apify Free plan credit | B2B email lookup API | 3,315 users and a 3.8 average from 4 reviews on December 15, 2026 |

## FAQ

### How do I find and verify a work email from a name and company domain?

Set `APIFY_TOKEN` and run `python3 python/fetch_smart_email.py --contact "First,Last,domain.com" --level mx` for a fast pattern and MX check, or use `--level smtp` for a live mailbox check where the network allows it. The starter returns one row per contact with the best address, confidence score, verification method and error details.

### Does this Actor send email?

No. SMTP verification stops at the `RCPT TO` command, before any message body is sent, so nothing lands in a recipient's inbox.

### Why is `is_verified` false on an Apify cloud run?

Apify blocks outbound port 25. The Actor tries SMTP, then falls back to the most likely pattern and sets `verification_method` to `pattern_fallback` with an explanatory `error`. Use `--level mx` when you only need format and mail-server checks, or add a proxy in the Actor input for SMTP access.

### How much does a run cost?

At the Free plan rate of $0.005 per result, 20 returned contacts cost about $0.10 plus the Actor Start event. Pass `--max-charge 0.05` (or any USD amount) to cap a run with Apify `maxTotalChargeUsd`.

### Can I pass a CSV list of contacts?

Yes. `--contacts-file contacts.csv` accepts headers `first_name,last_name,domain` or `first,last,domain`, and `--contacts-file contacts.json` accepts a JSON array of objects with those keys. Use `--csv found.csv` to write a flat result table.

### How do I run the tests?

```bash
python3 -m unittest discover -s tests -p 'test_*.py'
```

## License

MIT
