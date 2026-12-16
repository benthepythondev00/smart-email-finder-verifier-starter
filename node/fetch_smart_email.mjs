#!/usr/bin/env node
// Zero-dependency Node.js 18+ CLI starter for the Smart Email Finder & Verifier Apify Actor.
//
// Usage:
//   export APIFY_TOKEN="apify_api_..."
//   node node/fetch_smart_email.mjs --contact "Tim,Cook,apple.com"
//   node node/fetch_smart_email.mjs --contacts-file contacts.csv --level mx --csv found.csv

import { readFile, writeFile } from "node:fs/promises";

const ACTOR_ID = "benthepythondev~smart-email-finder-verifier";
const API_BASE = "https://api.apify.com/v2";
const PRODUCT_URL = "https://apify.com/benthepythondev/smart-email-finder-verifier";
const TOKEN_URL = "https://console.apify.com/settings/integrations";

const LEVELS = ["format", "mx", "smtp"];
const MIN_PATTERNS = 1;
const MAX_PATTERNS = 14;
const MIN_TIMEOUT = 3;
const MAX_TIMEOUT = 30;

const CSV_COLUMNS = [
  "email", "first_name", "last_name", "domain", "is_valid_format",
  "has_mx_records", "is_verified", "is_catch_all", "confidence_score",
  "confidence_band", "needs_review", "verification_method", "smtp_code",
  "smtp_message", "mx_host", "patterns_tried", "verification_time_ms", "error",
];

const DOMAIN_RE = /^[a-z0-9](?:[a-z0-9-]*[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]*[a-z0-9])?)+$/;

export function buildContact(firstName, lastName, domain) {
  const first = String(firstName ?? "").trim();
  const last = String(lastName ?? "").trim();
  const cleanDomain = String(domain ?? "").trim().toLowerCase().replace(/^@+/, "");
  if (!first || !last) throw new Error("first_name and last_name are required");
  if (!DOMAIN_RE.test(cleanDomain)) {
    throw new Error(`invalid domain: "${domain}" (use a plain host such as example.com)`);
  }
  return { first_name: first, last_name: last, domain: cleanDomain };
}

export function parseContactArg(value) {
  const parts = String(value ?? "").split(",").map((part) => part.trim());
  if (parts.length !== 3) {
    throw new Error('--contact must be "First,Last,Domain", for example "Tim,Cook,apple.com"');
  }
  return buildContact(parts[0], parts[1], parts[2]);
}

function parseCsvLine(line) {
  const cells = [];
  let current = "";
  let quoted = false;
  for (let i = 0; i < line.length; i += 1) {
    const ch = line[i];
    if (quoted) {
      if (ch === '"' && line[i + 1] === '"') { current += '"'; i += 1; }
      else if (ch === '"') quoted = false;
      else current += ch;
    } else if (ch === '"') quoted = true;
    else if (ch === ",") { cells.push(current); current = ""; }
    else current += ch;
  }
  cells.push(current);
  return cells;
}

function headerIndexes(header) {
  const normalized = header.map((cell) => cell.trim().toLowerCase().replaceAll(" ", "_"));
  const aliases = {
    first_name: ["first_name", "first", "firstname", "given_name"],
    last_name: ["last_name", "last", "lastname", "surname", "family_name"],
    domain: ["domain", "company_domain", "website", "company"],
  };
  const found = {};
  for (const [key, names] of Object.entries(aliases)) {
    const index = normalized.findIndex((cell) => names.includes(cell));
    if (index !== -1) found[key] = index;
  }
  if (found.domain !== undefined && (found.first_name !== undefined || found.last_name !== undefined)) return found;
  return null;
}

export function parseContactsCsv(text) {
  const rows = text.split(/\r?\n/).map(parseCsvLine).filter((row) => row.some((cell) => cell.trim()));
  if (!rows.length) return [];
  const indexes = headerIndexes(rows[0]);
  const dataRows = indexes ? rows.slice(1) : rows;
  const contacts = [];
  dataRows.forEach((row, offset) => {
    const lineNumber = indexes ? offset + 2 : offset + 1;
    try {
      let first;
      let last;
      let domain;
      if (indexes) {
        first = row[indexes.first_name ?? 0] ?? "";
        last = row[indexes.last_name ?? 1] ?? "";
        domain = row[indexes.domain] ?? "";
      } else {
        if (row.length < 3) throw new Error("expected first_name,last_name,domain");
        [first, last, domain] = row;
      }
      contacts.push(buildContact(first, last, domain));
    } catch (error) {
      throw new Error(`contact line ${lineNumber}: ${error.message}`);
    }
  });
  return contacts;
}

export async function parseContactsFile(path) {
  const text = await readFile(path, "utf8");
  const stripped = text.trimStart();
  if (path.toLowerCase().endsWith(".json") || stripped.startsWith("[") || stripped.startsWith("{")) {
    let payload;
    try {
      payload = JSON.parse(text);
    } catch (error) {
      throw new Error(`${path} is not valid JSON: ${error.message}`);
    }
    const rows = Array.isArray(payload) ? payload : payload?.contacts;
    if (!Array.isArray(rows)) throw new Error(`${path} must contain a JSON array of contacts`);
    return rows.map((row, index) => {
      if (!row || typeof row !== "object" || Array.isArray(row)) {
        throw new Error(`contact ${index + 1}: expected an object with first_name, last_name and domain`);
      }
      try {
        return buildContact(row.first_name, row.last_name, row.domain);
      } catch (error) {
        throw new Error(`contact ${index + 1}: ${error.message}`);
      }
    });
  }
  return parseContactsCsv(text);
}

export function buildInput({
  contacts,
  maxPatterns = 8,
  level = "smtp",
  detectCatchAll = true,
  timeout = 5,
} = {}) {
  if (!Array.isArray(contacts) || !contacts.length) {
    throw new Error("provide at least one contact with --contact or --contacts-file");
  }
  const cleanLevel = String(level ?? "").trim().toLowerCase();
  if (!LEVELS.includes(cleanLevel)) throw new Error("level must be format, mx or smtp");
  const parsedPatterns = Math.trunc(Number(maxPatterns));
  const parsedTimeout = Math.trunc(Number(timeout));
  return {
    contacts: contacts.map((contact) => buildContact(contact.first_name, contact.last_name, contact.domain)),
    maxPatternsToTest: Math.max(MIN_PATTERNS, Math.min(MAX_PATTERNS, Number.isFinite(parsedPatterns) ? parsedPatterns : 8)),
    verificationLevel: cleanLevel,
    detectCatchAll: Boolean(detectCatchAll),
    timeout: Math.max(MIN_TIMEOUT, Math.min(MAX_TIMEOUT, Number.isFinite(parsedTimeout) ? parsedTimeout : 5)),
  };
}

export function buildRunUrl({ maxChargeUsd = null, runTimeoutSecs = null } = {}) {
  const params = new URLSearchParams();
  if (maxChargeUsd !== null && maxChargeUsd !== undefined) params.set("maxTotalChargeUsd", Number(maxChargeUsd).toFixed(4));
  if (runTimeoutSecs !== null && runTimeoutSecs !== undefined) params.set("timeout", String(Math.trunc(runTimeoutSecs)));
  const query = params.toString();
  return `${API_BASE}/acts/${ACTOR_ID}/run-sync-get-dataset-items${query ? `?${query}` : ""}`;
}

function scoreNumber(value) {
  if (typeof value !== "number" || !Number.isFinite(value)) return null;
  return value;
}

export function confidenceBand(score) {
  const number = scoreNumber(score);
  if (number === null) return "none";
  if (number >= 80) return "high";
  if (number >= 50) return "medium";
  return "low";
}

export function needsReview(row) {
  if (!row.email) return false;
  const score = scoreNumber(row.confidence_score);
  return row.is_verified !== true || Boolean(row.is_catch_all) || score === null || score < 80;
}

export function normalizeRow(row) {
  return {
    ...row,
    confidence_band: row.email ? confidenceBand(row.confidence_score) : "none",
    needs_review: needsReview(row),
  };
}

export function flattenRow(row) {
  const normal = normalizeRow(row);
  const flat = {};
  for (const column of CSV_COLUMNS) flat[column] = normal[column] ?? null;
  return flat;
}

function csvCell(value) {
  if (value === null || value === undefined) return "";
  const text = String(value);
  return /[",\n\r]/.test(text) ? `"${text.replaceAll('"', '""')}"` : text;
}

export function toCsv(rows) {
  const lines = [CSV_COLUMNS.join(",")];
  for (const row of rows) {
    const flat = flattenRow(row);
    lines.push(CSV_COLUMNS.map((column) => csvCell(flat[column])).join(","));
  }
  return `${lines.join("\n")}\n`;
}

export function parseArgs(argv) {
  const options = {
    contacts: [], contactsFile: null, maxPatterns: 8, level: "smtp",
    detectCatchAll: true, smtpTimeout: 5, minConfidence: null,
    maxCharge: null, runTimeout: null, token: null, output: null,
    csvPath: null, dryRun: false, help: false,
  };
  const valueFlags = {
    "--contact": "contact", "--contacts-file": "contactsFile", "--max-patterns": "maxPatterns",
    "--level": "level", "--smtp-timeout": "smtpTimeout", "--min-confidence": "minConfidence",
    "--max-charge": "maxCharge", "--run-timeout": "runTimeout", "--token": "token",
    "--output": "output", "--csv": "csvPath",
  };
  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (arg === "--dry-run") options.dryRun = true;
    else if (arg === "--no-catch-all") options.detectCatchAll = false;
    else if (arg === "--help" || arg === "-h") options.help = true;
    else if (valueFlags[arg]) {
      if (i + 1 >= argv.length) throw new Error(`${arg} needs a value`);
      const key = valueFlags[arg];
      const value = argv[++i];
      if (key === "contact") options.contacts.push(value);
      else options[key] = value;
    } else {
      throw new Error(`unknown argument: ${arg}`);
    }
  }
  return options;
}

function summarize(rows) {
  if (!rows.length) return "0 contact results returned";
  const verified = rows.filter((row) => row.is_verified === true).length;
  const review = rows.filter((row) => row.needs_review === true).length;
  return `${rows.length} contact result(s): ${verified} verified, ${review} need review`;
}

function numberOrNull(value) {
  if (value === null || value === undefined) return null;
  const parsed = Number(value);
  if (!Number.isFinite(parsed)) throw new Error(`expected a number, got "${value}"`);
  return parsed;
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  if (args.help) {
    console.log(`Find and verify work emails with the Smart Email Finder & Verifier Apify Actor.

Options:
  --contact "Tim,Cook,apple.com"   Contact as First,Last,Domain (repeatable)
  --contacts-file contacts.csv     CSV (first_name,last_name,domain) or JSON array
  --max-patterns 8                 Patterns to test per contact (1-14, default 8)
  --level smtp                     format, mx or smtp (default: smtp)
  --no-catch-all                   Skip catch-all domain detection
  --smtp-timeout 5                 SMTP timeout in seconds (3-30)
  --min-confidence 50              Only print rows with confidence at least this value
  --max-charge 0.05                Apify maxTotalChargeUsd spending cap
  --run-timeout 300                Apify run timeout in seconds
  --output rows.json               Write full JSON rows
  --csv rows.csv                   Write a flat CSV
  --dry-run                        Print the request without calling Apify

Token: set APIFY_TOKEN (free token at ${TOKEN_URL})
Actor page: ${PRODUCT_URL}`);
    return;
  }
  let payload;
  try {
    const contacts = [];
    if (args.contactsFile) contacts.push(...(await parseContactsFile(args.contactsFile)));
    for (const value of args.contacts) contacts.push(parseContactArg(value));
    payload = buildInput({
      contacts,
      maxPatterns: Number(args.maxPatterns),
      level: args.level,
      detectCatchAll: args.detectCatchAll,
      timeout: Number(args.smtpTimeout),
    });
  } catch (error) {
    console.error(`Input error: ${error.message}`);
    process.exitCode = 2;
    return;
  }
  let url;
  try {
    url = buildRunUrl({
      maxChargeUsd: numberOrNull(args.maxCharge),
      runTimeoutSecs: numberOrNull(args.runTimeout),
    });
  } catch (error) {
    console.error(`Input error: ${error.message}`);
    process.exitCode = 2;
    return;
  }
  if (args.dryRun) {
    console.log(JSON.stringify({ url, input: payload }, null, 2));
    return;
  }
  const token = args.token || process.env.APIFY_TOKEN || "";
  if (!token) {
    console.error(`Missing APIFY_TOKEN. Get a free token at ${TOKEN_URL} and export APIFY_TOKEN.`);
    process.exitCode = 2;
    return;
  }
  let response;
  try {
    response = await fetch(url, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${token}`,
        "Content-Type": "application/json",
        "User-Agent": "smart-email-finder-verifier-starter/1.0",
      },
      body: JSON.stringify(payload),
    });
  } catch (error) {
    console.error(`Could not reach the Apify API: ${error.message}`);
    process.exitCode = 1;
    return;
  }
  const text = await response.text();
  if (!response.ok) {
    console.error(`Apify API returned HTTP ${response.status}: ${text.slice(0, 500)}`);
    process.exitCode = 1;
    return;
  }
  let rows;
  try {
    rows = JSON.parse(text);
  } catch {
    console.error(`Unexpected response from the Apify API: ${text.slice(0, 500)}`);
    process.exitCode = 1;
    return;
  }
  if (!Array.isArray(rows)) {
    console.error(`Unexpected response from the Apify API: ${text.slice(0, 500)}`);
    process.exitCode = 1;
    return;
  }
  let normalized = rows.map(normalizeRow);
  if (args.minConfidence !== null && args.minConfidence !== undefined) {
    const threshold = Number(args.minConfidence);
    if (!Number.isFinite(threshold)) {
      console.error("Input error: --min-confidence must be a number");
      process.exitCode = 2;
      return;
    }
    normalized = normalized.filter((row) => scoreNumber(row.confidence_score) !== null && scoreNumber(row.confidence_score) >= threshold);
  }
  if (args.output) await writeFile(args.output, `${JSON.stringify(normalized, null, 2)}\n`, "utf8");
  if (args.csvPath) await writeFile(args.csvPath, toCsv(normalized), "utf8");
  if (args.output || args.csvPath) {
    console.error(summarize(normalized));
    if (args.output) console.error(`JSON: ${args.output}`);
    if (args.csvPath) console.error(`CSV: ${args.csvPath}`);
  } else {
    console.log(JSON.stringify(normalized, null, 2));
  }
}

if (import.meta.url === `file://${process.argv[1]}`) {
  main().catch((error) => {
    console.error(error.message);
    process.exitCode = 1;
  });
}
