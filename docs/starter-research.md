# Starter research and live verification (2026-12-15)

## Product

- Live Actor: https://apify.com/benthepythondev/smart-email-finder-verifier (Apify actor id `7dAAHt5qShheCXczz`, public, username `benthepythondev`).
- OpenAPI definition: https://apify.com/benthepythondev/smart-email-finder-verifier/api/openapi
- Live pricing from the Apify API: Pay Per Event at $0.005 per result on Free ($5.00 per 1,000), $0.0045 Bronze, $0.00425 Silver, $0.004 Gold, $0.00375 Platinum, $0.0035 Diamond, plus Actor Start at $0.00005 per GB on Free. The repository's `.actor/actor_pricing.json` file lists a different planned value; the live API pricing is what this starter documents.
- Input schema: `contacts` (array of `first_name`, `last_name`, `domain`), `csvInput` (alternative CSV text), `maxPatternsToTest` (1-14, default 8), `verificationLevel` (`format`, `mx`, `smtp`, default `smtp`), `detectCatchAll` (boolean, default true), `timeout` (3-30 seconds, default 5), optional `proxyConfiguration`.
- Output fields: `email`, `first_name`, `last_name`, `domain`, `is_valid_format`, `has_mx_records`, `is_verified`, `is_catch_all`, `confidence_score`, `verification_method`, `smtp_code`, `smtp_message`, `mx_host`, `patterns_tried`, `verification_time_ms`, `error`.
- Live Store stats on 2026-12-15: 166 total users, 1,077 total runs, 0 reviews, 0 rating, 2 users in the last 30 days; 4 of 4 public runs in the previous 30 days succeeded.

## Apify actors in the same category (read 2026-12-15)

| Actor | Price shown | Users | 30-day runs | Rating | Notes |
|---|---|---:|---:|---|---|
| [clearpath/email-finder-api](https://apify.com/clearpath/email-finder-api) | $0.005 start plus $0.008 per pattern tested | 3,315 | 5,654 | 3.8 (4 reviews) | Largest email finder actor found in the store search; charges per tested pattern |
| [snipercoder/email-finder-by-name-and-domain](https://apify.com/snipercoder/email-finder-by-name-and-domain) | $0.001 per result on Free ($1 per 1,000) | 1,612 | 10,588 | 5.0 (3 reviews) | Cheapest per-result actor in the search results |
| [snipercoder/bulk-linkedin-email-finder](https://apify.com/snipercoder/bulk-linkedin-email-finder) | $0.0008 per email found | 5,185 | 516,883 | not recorded | LinkedIn-profile input rather than name plus domain |
| [vulnv/linkedin-email-finder](https://apify.com/vulnv/linkedin-email-finder) | not recorded | 6,595 | 1,358,520 | not recorded | Leader by total users; LinkedIn-profile based |
| [mambalabs/people-finder](https://apify.com/mambalabs/people-finder) | $3.40 per 1,000 people found | 40 | 102 | no ratings | Multi-provider waterfall with separate email-found and email-verified events |
| [studio001/b2b-email-finder-smtp-mx-verifier](https://apify.com/studio001/b2b-email-finder-smtp-mx-verifier) | $0.49 per 1,000 verified deliverable emails | 1 | not recorded | no ratings | New listing with broad verification claims |

The Store search on 2026-12-15 returned 10 email-finder actors on the first page. Our Actor is priced mid-pack per result ($0.005) and is the only one in that page that bundles pattern discovery, MX checks, SMTP verification, catch-all detection and a confidence score in one input. The gap this starter closes is onboarding: a developer gets a working first result in one command without reading the Apify UI or writing the API request.

## Non-Apify competitors (fetched 2026-12-15)

| Vendor | Price | Free tier | Scope | Source |
|---|---|---|---|---|
| Hunter.io | Starter $34/mo annual, $49/mo monthly for 2,000 credits; Growth $104/$149; Scale $209/$299 | 50 credits/mo | Email Finder, Verifier, Domain Search, Sequences | https://hunter.io/pricing |
| MillionVerifier | 50,000 credits for $89 ($0.00178 per credit); 1 million for $449 | 100 credits | Email verification, catch-all handling, API | https://www.millionverifier.com/ |
| ZeroBounce | $39 for 2,000 credits; ZeroBounce ONE $99/mo; Email Finder 20 credits per successful query | 100 monthly validations | Validation, scoring, Email Finder | https://www.zerobounce.net/pricing |

## Voice of the customer

- MillionVerifier homepage testimonial: "I just verified over 300K email addresses. Results came back fast and the bounce rate dropped from 7% to under 1%." (JWells, Email Marketing Lead), https://www.millionverifier.com/
- GTM Bud's Hunter.io review (2026-10-19) reports the 4.4/5 G2 score across more than 630 reviews and names data staleness and thin coverage on small companies as the recurring complaints, plus credit depletion on the free tier, https://gtmbud.com/blog/hunter-io-review
- Trustpilot pages for Hunter.io and Apify returned HTTP 403 to the research fetcher on 2026-12-15, so no Trustpilot quote is reproduced here.

## Gap this starter closes

1. Zero-dependency Python and Node.js CLIs with the same flags, contact parsing from CSV or JSON, validation and a dry-run preview.
2. Two derived review fields (`confidence_band` and `needs_review`) so a list can be triaged without inspecting raw scores.
3. A spending cap, JSON output and CSV export without extra packages.
4. A README with real rows from a live run, exact live pricing, honest notes about blocked port 25 fallback, and an FAQ an assistant can quote.

## Search terms

- "email finder api python"
- "verify work email from name and domain"
- "smtp email verification api"
- "bulk email finder cli"
- "email finder verifier node.js"
- "apify email finder actor"
- "catch-all domain detection"
- "find corporate email pattern"

## Live verification (2026-12-15)

- `--level mx` run for `Tim,Cook,apple.com` with `maxPatternsToTest: 8`, `detectCatchAll: true`, `timeout: 5` returned HTTP 201 in about 3 seconds with one row: `tim.cook@apple.com`, `verification_method: "mx"`, `is_verified: false`, `confidence_score: 50`, `mx_host: "mx-in.g.apple.com"`, `has_mx_records: true`, `is_valid_format: true`.
- `--level smtp` async run `CJbtyE3u7LLUqBnHM` (dataset `hyfMLfrjkFTh6ftKj`) succeeded after about 2 minutes 30 seconds with two rows for Tim Cook and Satya Nadella. Both returned `verification_method: "pattern_fallback"`, `is_verified: false`, `confidence_score: 45`, `has_mx_records: true`, and `error: "SMTP verification blocked/timeout - using pattern-based guess"`.
- Both CLIs share the same argument names and normalization. `python3 -m unittest discover -s tests -p 'test_*.py'` covers contact parsing, input validation, URL caps, derived fields, CSV output and Python and Node dry-run output.

## Sources

- https://apify.com/benthepythondev/smart-email-finder-verifier
- https://apify.com/benthepythondev/smart-email-finder-verifier/api/openapi
- https://apify.com/clearpath/email-finder-api
- https://apify.com/snipercoder/email-finder-by-name-and-domain
- https://apify.com/snipercoder/bulk-linkedin-email-finder
- https://apify.com/vulnv/linkedin-email-finder
- https://apify.com/mambalabs/people-finder
- https://apify.com/studio001/b2b-email-finder-smtp-mx-verifier
- https://hunter.io/pricing
- https://www.millionverifier.com/
- https://www.zerobounce.net/pricing
- https://gtmbud.com/blog/hunter-io-review
- https://console.apify.com/settings/integrations
- https://docs.apify.com/api/v2#/reference/actors/run-collection/run-sync-get-dataset-items
