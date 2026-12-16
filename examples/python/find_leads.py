#!/usr/bin/env python3
"""Find local businesses with a phone number and no website.

Starts a Maps Harvest search, waits for it and saves the leads as leads.csv.
Python 3.8 or newer, standard library only.

    export MAPSHARVEST_API_KEY=your_key
    python find_leads.py

Each lead uses 1 credit. API reference: https://www.mapsharvest.com/docs?utm_source=github&utm_medium=kit&utm_campaign=maps-harvest-kit
"""

import json
import os
import sys
import time
import urllib.error
import urllib.request

API_BASE = "https://api.mapsharvest.com"

# Your search. Field names are the API's own (POST /scrape).
SEARCH = {
    "query": "Nail salon",        # business type, as you would type it into Google Maps
    "country": "us",              # us, uk, canada, australia, germany or egypt
    "states": "Ohio",             # one or more states or regions, comma-separated
    "cities": "Columbus",         # optional: leave this line out to search every city in the states
    "exclude_website": True,      # only businesses without a website
    "require_phone": True,        # only businesses with a phone number
    "max_total_results": 25,      # stop at this many leads in total
    "name": "Kit example: nail salons in Columbus",
}
OUTPUT = "leads.csv"

API_KEY = os.environ.get("MAPSHARVEST_API_KEY", "").strip()


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """Never follow a redirect, so the key cannot be sent to another host."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


OPENER = urllib.request.build_opener(NoRedirect)


def fail(message):
    print("Error: " + message, file=sys.stderr)
    sys.exit(1)


def call(method, path, body=None):
    """Call the API. Returns (status, body bytes); status 0 means no answer."""
    headers = {"Authorization": "Bearer " + API_KEY, "User-Agent": "maps-harvest-kit/1.0 (python example)"}
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(API_BASE + path, data=data, headers=headers, method=method)
    try:
        with OPENER.open(request, timeout=120) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.read()
    except (urllib.error.URLError, OSError) as error:
        return 0, str(getattr(error, "reason", error)).encode("utf-8")


def explain(status, raw):
    """One plain line for an error answer. Errors carry a JSON "detail"."""
    try:
        detail = json.loads(raw.decode("utf-8", "replace")).get("detail", "")
    except (ValueError, AttributeError):
        detail = raw.decode("utf-8", "replace")[:200]
    if not isinstance(detail, str):
        detail = json.dumps(detail)
    hints = {
        0: "Could not reach the Maps Harvest API",
        401: "Maps Harvest did not accept the API key. Check MAPSHARVEST_API_KEY",
        402: "This account has no credits left",
        429: "A search is already running on this account (one at a time)",
        503: "Searches are paused for maintenance. Nothing was started",
    }
    hint = hints.get(status, "Maps Harvest answered %s" % status)
    return "%s: %s" % (hint, detail) if detail else hint


def main():
    if not API_KEY:
        fail("MAPSHARVEST_API_KEY is not set. Create a key in the Maps Harvest dashboard "
             "(Integrations, API access) and set it in your shell.")

    # 1. Start the search.
    status, raw = call("POST", "/scrape", SEARCH)
    if status != 200:
        fail(explain(status, raw))
    job_id = json.loads(raw)["job_id"]
    print("Search started:", job_id)

    # 2. Check it every 5 seconds while it is working. A 5xx or no answer
    #    means the API is restarting, so that is retried for up to a minute.
    retries = 0
    while True:
        status, raw = call("GET", "/jobs/" + job_id)
        if status == 0 or status >= 500:
            retries += 1
            if retries > 12:
                fail(explain(status, raw))
            time.sleep(5)
            continue
        if status != 200:
            fail(explain(status, raw))
        retries = 0
        job = json.loads(raw)
        print("  %s: %s leads" % (job["status"], job.get("rows_written", 0)))
        if job["status"] not in ("queued", "running", "stopping"):
            break  # completed, stopped, failed or interrupted
        time.sleep(5)

    if not job.get("rows_written"):
        fail(("The search ended as %s with no leads. %s" % (job["status"], job.get("error") or "")).strip())

    # 3. Download the CSV. A search that ended early keeps the leads it found.
    status, raw = call("GET", "/jobs/%s/download?fmt=csv" % job_id)
    if status != 200:
        fail(explain(status, raw))
    with open(OUTPUT, "wb") as fh:
        fh.write(raw)
    print("Saved %s leads to %s (%s)" % (job["rows_written"], OUTPUT, job["status"]))
    if job["status"] == "interrupted":
        print("The search was interrupted. Continue it with POST /jobs/%s/resume." % job_id)


if __name__ == "__main__":
    main()
