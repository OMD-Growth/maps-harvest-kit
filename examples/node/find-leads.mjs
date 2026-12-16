#!/usr/bin/env node
// Find local businesses with a phone number and no website.
//
// Starts a Maps Harvest search, waits for it and saves the leads as leads.csv.
// Node 18 or newer (built-in fetch), no packages to install.
//
//   export MAPSHARVEST_API_KEY=your_key
//   node find-leads.mjs
//
// Each lead uses 1 credit. API reference: https://www.mapsharvest.com/docs?utm_source=github&utm_medium=kit&utm_campaign=maps-harvest-kit

import { writeFile } from "node:fs/promises";

const API_BASE = "https://api.mapsharvest.com";

// Your search. Field names are the API's own (POST /scrape).
const SEARCH = {
  query: "Nail salon",       // business type, as you would type it into Google Maps
  country: "us",             // us, uk, canada, australia, germany or egypt
  states: "Ohio",            // one or more states or regions, comma-separated
  cities: "Columbus",        // optional: leave this line out to search every city in the states
  exclude_website: true,     // only businesses without a website
  require_phone: true,       // only businesses with a phone number
  max_total_results: 25,     // stop at this many leads in total
  name: "Kit example: nail salons in Columbus",
};
const OUTPUT = "leads.csv";

const API_KEY = (process.env.MAPSHARVEST_API_KEY || "").trim();

function fail(message) {
  console.error(`Error: ${message}`);
  process.exit(1);
}

// Call the API. redirect: "error" means the key is never sent to another host.
// Returns the Response, or null when there was no answer at all.
async function call(method, path, body) {
  const headers = {
    Authorization: `Bearer ${API_KEY}`,
    "User-Agent": "maps-harvest-kit/1.0 (node example)",
  };
  if (body) headers["Content-Type"] = "application/json";
  try {
    return await fetch(`${API_BASE}${path}`, {
      method,
      headers,
      body: body ? JSON.stringify(body) : undefined,
      redirect: "error",
      signal: AbortSignal.timeout(120_000),
    });
  } catch {
    return null;
  }
}

// One plain line for an error answer. Errors carry a JSON "detail".
async function explain(res) {
  if (!res) return "Could not reach the Maps Harvest API";
  let detail = "";
  try {
    const data = await res.json();
    detail = typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail ?? "");
  } catch {
    // no JSON body
  }
  const hints = {
    401: "Maps Harvest did not accept the API key. Check MAPSHARVEST_API_KEY",
    402: "This account has no credits left",
    429: "A search is already running on this account (one at a time)",
    503: "Searches are paused for maintenance. Nothing was started",
  };
  const hint = hints[res.status] || `Maps Harvest answered ${res.status}`;
  return detail ? `${hint}: ${detail}` : hint;
}

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

async function main() {
  if (!API_KEY) {
    fail(
      "MAPSHARVEST_API_KEY is not set. Create a key in the Maps Harvest dashboard " +
        "(Integrations, API access) and set it in your shell.",
    );
  }

  // 1. Start the search.
  const started = await call("POST", "/scrape", SEARCH);
  if (!started || !started.ok) fail(await explain(started));
  const { job_id: jobId } = await started.json();
  console.log("Search started:", jobId);

  // 2. Check it every 5 seconds while it is working. A 5xx or no answer
  //    means the API is restarting, so that is retried for up to a minute.
  let job;
  let retries = 0;
  for (;;) {
    const res = await call("GET", `/jobs/${jobId}`);
    if (!res || res.status >= 500) {
      if (++retries > 12) fail(await explain(res));
      await sleep(5000);
      continue;
    }
    if (!res.ok) fail(await explain(res));
    retries = 0;
    job = await res.json();
    console.log(`  ${job.status}: ${job.rows_written ?? 0} leads`);
    // anything else is final: completed, stopped, failed or interrupted
    if (!["queued", "running", "stopping"].includes(job.status)) break;
    await sleep(5000);
  }

  if (!job.rows_written) {
    fail(`The search ended as ${job.status} with no leads. ${job.error ?? ""}`.trim());
  }

  // 3. Download the CSV. A search that ended early keeps the leads it found.
  const file = await call("GET", `/jobs/${jobId}/download?fmt=csv`);
  if (!file || !file.ok) fail(await explain(file));
  await writeFile(OUTPUT, Buffer.from(await file.arrayBuffer()));
  console.log(`Saved ${job.rows_written} leads to ${OUTPUT} (${job.status})`);
  if (job.status === "interrupted") {
    console.log(`The search was interrupted. Continue it with POST /jobs/${jobId}/resume.`);
  }
}

main().catch((error) => fail(error?.message || String(error)));
