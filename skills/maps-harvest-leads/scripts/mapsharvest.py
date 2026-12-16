#!/usr/bin/env python3
"""Maps Harvest helper for the maps-harvest-leads skill.

Starts a lead search with the Maps Harvest API, waits for it, downloads the
file and prints a short summary of what is in it.

Python standard library only. Nothing to install.

The API key is read from the MAPSHARVEST_API_KEY environment variable. It is
sent only to api.mapsharvest.com, and it is never printed or written to disk.

API reference: https://www.mapsharvest.com/docs?utm_source=github&utm_medium=kit&utm_campaign=maps-harvest-kit
"""

import argparse
import csv
import json
import os
import re
import statistics
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

API_BASE = "https://api.mapsharvest.com"
KEY_ENV = "MAPSHARVEST_API_KEY"
USER_AGENT = "maps-harvest-kit/1.0 (maps-harvest-leads skill)"
UTM = "utm_source=github&utm_medium=kit&utm_campaign=maps-harvest-kit"
PRICING_URL = "https://www.mapsharvest.com/pricing?" + UTM
SIGNUP_URL = "https://www.mapsharvest.com/signup?" + UTM

# A search is still working while its status is one of these (API docs,
# "Statuses"). Anything else is final.
ACTIVE = ("queued", "running", "stopping")
POLL_SECONDS = 5
# A 5xx while polling means the API is restarting, so that is retried for up
# to a minute, as the API docs' own examples do.
MAX_POLL_RETRIES = 12

EXIT_OK = 0
EXIT_API = 1
EXIT_USAGE = 2
EXIT_STILL_RUNNING = 3
EXIT_NO_LEADS = 4

JOB_ID_RE = re.compile(r"^[A-Za-z0-9_-]{6,64}$")


class KitError(Exception):
    """A problem to show the user as one plain line."""

    exit_code = EXIT_API


class UsageError(KitError):
    exit_code = EXIT_USAGE


class ApiError(KitError):
    def __init__(self, status, detail="", retry_after=None):
        self.status = status
        self.detail = detail or ""
        self.retry_after = retry_after
        super().__init__(self.message())

    def message(self):
        detail = self.detail.strip()
        if self.status == 0:
            return "Could not reach the Maps Harvest API (%s). Check your connection and try again." % (
                detail or "no answer"
            )
        if self.status == 400:
            return "Maps Harvest did not accept the request: %s" % (detail or "check the search settings.")
        if self.status == 401:
            return (
                "Maps Harvest did not accept the API key (%s). Check %s, or create a new key in the "
                "dashboard under Integrations, API access." % (detail or "401", KEY_ENV)
            )
        if self.status == 402:
            return "This account has no credits left. Top up or pick a plan at %s, then try again." % PRICING_URL
        if self.status == 403:
            return "Not available for this account or plan: %s" % (detail or "403 Forbidden.")
        if self.status == 404:
            return "Maps Harvest could not find that search. Check the search ID."
        if self.status == 409:
            return "That search can no longer be continued (%s). Start a new search." % (detail or "409")
        if self.status == 429:
            return (
                "A search is already running on this account, and every account runs one search at a time. "
                "Wait for it to finish, or stop it, then try again."
            )
        if self.status == 503:
            when = " Retry after %s seconds." % self.retry_after if self.retry_after else ""
            return "Searches are paused for maintenance. Nothing was started. Try again later.%s" % when
        return "Maps Harvest answered %s. %s" % (self.status, detail or "Try again in a moment.")


def log(message):
    print(message, file=sys.stderr, flush=True)


def api_key():
    key = (os.environ.get(KEY_ENV) or "").strip()
    if not key:
        raise UsageError(
            "%s is not set. Create a key in the Maps Harvest dashboard (Integrations, API access), then set it "
            "in your shell, for example: export %s=your_key. No account yet? %s" % (KEY_ENV, KEY_ENV, SIGNUP_URL)
        )
    if any(ch.isspace() for ch in key):
        raise UsageError("%s contains a space or a line break. Set it to the key alone." % KEY_ENV)
    return key


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Never follow a redirect, so the key cannot be sent to another host."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_OPENER = urllib.request.build_opener(_NoRedirect)


def _detail_from(body_bytes):
    try:
        data = json.loads(body_bytes.decode("utf-8", "replace"))
    except ValueError:
        return ""
    if isinstance(data, dict):
        detail = data.get("detail")
        if isinstance(detail, str):
            return detail
        if detail is not None:
            return json.dumps(detail)[:300]
    return ""


def request(method, path, body=None, timeout=60):
    """Call the API and return the open response. Raises ApiError."""
    headers = {
        "Authorization": "Bearer " + api_key(),
        "Accept": "application/json",
        "User-Agent": USER_AGENT,
    }
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(API_BASE + path, data=data, headers=headers, method=method)
    try:
        return _OPENER.open(req, timeout=timeout)
    except urllib.error.HTTPError as exc:
        try:
            detail = _detail_from(exc.read())
        except Exception:
            detail = ""
        raise ApiError(exc.code, detail, exc.headers.get("Retry-After") if exc.headers else None)
    except urllib.error.URLError as exc:
        raise ApiError(0, str(exc.reason))
    except (TimeoutError, OSError) as exc:
        raise ApiError(0, str(exc))


def api_json(method, path, body=None):
    with request(method, path, body) as resp:
        status = resp.status
        raw = resp.read()
    try:
        return json.loads(raw.decode("utf-8"))
    except ValueError:
        raise ApiError(status, "The answer was not JSON.")


def check_job_id(job_id):
    if not JOB_ID_RE.match(job_id or ""):
        raise UsageError("That does not look like a search ID: %r" % job_id)
    return job_id


def split_list(value):
    return [part.strip() for part in (value or "").split(",") if part.strip()]


# ---------- starting a search ----------

def build_search(args):
    """The JSON body for POST /scrape. Field names are the API's own."""
    states = split_list(args.states)
    if not args.query.strip() or not states:
        raise UsageError("A search needs --query (the business type) and --states (one or more states or regions).")
    if args.max_leads < 1:
        raise UsageError("--max-leads must be 1 or more.")
    if args.min_rating is not None and not 0 <= args.min_rating <= 5:
        raise UsageError("--min-rating must be between 0 and 5.")
    body = {
        "query": args.query.strip(),
        "country": (args.country or "us").strip().lower(),
        "states": ",".join(states),
        "max_total_results": args.max_leads,
    }
    cities = split_list(args.cities)
    if cities:
        body["cities"] = ",".join(cities)
    if args.max_per_city:
        body["max_results_per_city"] = args.max_per_city
    if args.category:
        body["category_filter"] = args.category.strip()
    if args.min_rating is not None:
        body["min_rating"] = args.min_rating
    if args.min_reviews is not None:
        body["min_reviews"] = args.min_reviews
    if args.max_reviews is not None:
        body["max_reviews"] = args.max_reviews
    if args.no_website:
        body["exclude_website"] = True
    if args.has_website:
        body["require_website"] = True
    if args.has_phone:
        body["require_phone"] = True
    if args.no_phone:
        body["exclude_phone"] = True
    if args.name:
        body["name"] = args.name.strip()[:200]
    return body


def expected_city_count(body):
    """How many cities the search should cover when city names were given.

    The same city name can exist in two of the chosen states, so the ceiling
    is names times states. None when no city names were given."""
    cities = split_list(body.get("cities"))
    if not cities:
        return None
    return len(cities) * max(1, len(split_list(body.get("states"))))


# ---------- waiting ----------

def progress_line(job):
    line = "%s: %s leads" % (job.get("status"), job.get("rows_written", 0))
    total = job.get("cities_total") or 0
    if total:
        line += ", %s of %s cities" % (job.get("cities_done", 0), total)
    return line


def wait_for(job_id, max_wait, expected_cities=None):
    """Poll GET /jobs/{id} until the search ends or max_wait seconds pass.

    Returns (job, notes). job is None when it is still running at the limit."""
    deadline = time.time() + max_wait
    retries = 0
    last_line = None
    notes = []
    guard_fired = False
    while True:
        try:
            job = api_json("GET", "/jobs/" + job_id)
            retries = 0
        except ApiError as exc:
            if (exc.status == 0 or exc.status >= 500) and retries < MAX_POLL_RETRIES:
                retries += 1
                time.sleep(POLL_SECONDS)
                continue
            raise
        line = progress_line(job)
        if line != last_line:
            log("  " + line)
            last_line = line
        status = job.get("status")
        if status not in ACTIVE:
            return job, notes
        total = job.get("cities_total") or 0
        if expected_cities and total > expected_cities and not guard_fired:
            # No city name matched, so the API is searching every city in the
            # states. Stop before that spends more credits. (A partial match,
            # fewer cities than names, is reported in finish().)
            guard_fired = True
            log("  No city name matched, so the search was covering all %s cities. Stopping it." % total)
            try:
                api_json("POST", "/scrape/%s/stop" % job_id)
            except ApiError as exc:
                log("  Could not stop it: %s" % exc.message())
            notes.append(
                "None of the city names matched a city in those states, so the search was about to cover all "
                "%s cities there. It was stopped. Check the spelling of the city, or leave --cities out to "
                "search every city on purpose." % total
            )
        if time.time() >= deadline:
            return None, notes
        time.sleep(POLL_SECONDS)


# ---------- downloading and summarising ----------

def unique_path(path):
    if not os.path.exists(path):
        return path
    stem, ext = os.path.splitext(path)
    n = 2
    while os.path.exists("%s-%d%s" % (stem, n, ext)):
        n += 1
    return "%s-%d%s" % (stem, n, ext)


def download(job_id, fmt, out_path):
    """GET /jobs/{id}/download?fmt=... into out_path. Returns the path."""
    query = urllib.parse.urlencode({"fmt": fmt})
    target = unique_path(out_path)
    folder = os.path.dirname(os.path.abspath(target))
    if not os.path.isdir(folder):
        os.makedirs(folder)
    with request("GET", "/jobs/%s/download?%s" % (job_id, query), timeout=120) as resp:
        with open(target, "wb") as fh:
            while True:
                chunk = resp.read(64 * 1024)
                if not chunk:
                    break
                fh.write(chunk)
    return target


def _norm(header):
    return re.sub(r"[^a-z0-9]+", "_", (header or "").strip().lower()).strip("_")


# The file's column names are labels ("Phone Number", "Review Count"). These
# are the normalised spellings each field can arrive under.
ALIASES = {
    "name": ("name",),
    "category": ("category",),
    "phone": ("phone_number", "phone"),
    "city": ("city",),
    "state": ("state",),
    "rating": ("rating",),
    "review_count": ("review_count", "reviews"),
    "website": ("website",),
}


def _clean(value):
    """Cell text for display. Files guard formula-like text with a leading '."""
    text = (value or "").strip()
    if len(text) > 1 and text[0] == "'" and text[1] in "=+-@":
        return text[1:]
    return text


def _to_float(value):
    try:
        return float(str(value).replace(",", "").strip())
    except ValueError:
        return None


def summarise(csv_path, sample_size=5):
    """Counts and a short sample from a Maps Harvest CSV file."""
    with open(csv_path, "r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        headers = reader.fieldnames or []
        lookup = {_norm(h): h for h in headers}
        rows = list(reader)

    def col(field):
        for alias in ALIASES[field]:
            if alias in lookup:
                return lookup[alias]
        return None

    def values(field):
        header = col(field)
        if not header:
            return None
        return [_clean(row.get(header)) for row in rows]

    def top(field, n):
        vals = values(field)
        if vals is None:
            return []
        counts = {}
        for v in vals:
            if v:
                counts[v] = counts.get(v, 0) + 1
        return sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:n]

    summary = {"file": csv_path, "leads": len(rows), "columns": headers}

    phones = values("phone")
    if phones is not None:
        summary["with_phone"] = sum(1 for v in phones if v)
    sites = values("website")
    if sites is not None:
        summary["with_website"] = sum(1 for v in sites if v)
        summary["without_website"] = sum(1 for v in sites if not v)
    ratings = [r for r in (_to_float(v) for v in (values("rating") or [])) if r is not None]
    if ratings:
        summary["average_rating"] = round(sum(ratings) / len(ratings), 2)
        summary["rated"] = len(ratings)
    reviews = [r for r in (_to_float(v) for v in (values("review_count") or [])) if r is not None]
    if reviews:
        summary["median_review_count"] = int(statistics.median(reviews))
    summary["top_cities"] = [{"city": k, "leads": n} for k, n in top("city", 5)]
    summary["top_categories"] = [{"category": k, "leads": n} for k, n in top("category", 3)]

    sample = []
    for row in rows[:sample_size]:
        item = {}
        for field in ("name", "city", "rating", "review_count"):
            header = col(field)
            if header:
                item[field] = _clean(row.get(header))
        site_header = col("website")
        if site_header:
            item["has_website"] = bool(_clean(row.get(site_header)))
        sample.append(item)
    summary["sample"] = sample
    return summary


def print_summary(summary):
    leads = summary.get("leads", 0)
    print("File: %s" % summary.get("file"))
    print("Leads: %s" % leads)
    if not leads:
        return
    if "with_phone" in summary:
        print("With a phone number: %s" % summary["with_phone"])
    if "without_website" in summary:
        print("Without a website: %s" % summary["without_website"])
        print("With a website: %s" % summary["with_website"])
    if "average_rating" in summary:
        print("Average rating: %s (from %s rated)" % (summary["average_rating"], summary["rated"]))
    if "median_review_count" in summary:
        print("Typical review count: %s" % summary["median_review_count"])
    if summary.get("top_cities"):
        print("Cities: " + ", ".join("%s (%s)" % (c["city"], c["leads"]) for c in summary["top_cities"]))
    if summary.get("top_categories"):
        print("Categories: " + ", ".join("%s (%s)" % (c["category"], c["leads"]) for c in summary["top_categories"]))
    if summary.get("sample"):
        print("First rows (phone numbers and the other columns are in the file):")
        for item in summary["sample"]:
            parts = [item.get("name") or "(no name)"]
            if item.get("city"):
                parts.append(item["city"])
            if item.get("rating"):
                rating = "rated %s" % item["rating"]
                if item.get("review_count"):
                    rating += " from %s reviews" % item["review_count"]
                parts.append(rating)
            if "has_website" in item:
                parts.append("has a website" if item["has_website"] else "no website")
            print("  - " + ", ".join(parts))


def finish(job_id, job, notes, args, requested_cities=None):
    """Download and summarise a search that has ended. Returns an exit code."""
    status = job.get("status")
    rows = job.get("rows_written") or 0
    reason = job.get("error")
    result = {"job_id": job_id, "status": status, "leads": rows, "notes": list(notes)}

    if reason:
        result["notes"].append("The search ended early: %s." % str(reason).rstrip("."))
    if status == "interrupted":
        result["notes"].append(
            "The search was interrupted. It keeps the leads it found. Continue it with: resume %s" % job_id
        )
    if job.get("dropped_fields"):
        result["notes"].append(
            "Columns not included in this plan were left out: %s." % ", ".join(job["dropped_fields"])
        )
    total = job.get("cities_total") or 0
    if requested_cities and total and total < len(requested_cities):
        result["notes"].append(
            "Only %s of the %s city names matched a city in those states. Check the spelling of the rest."
            % (total, len(requested_cities))
        )

    code = EXIT_OK
    if rows > 0:
        out = args.out or "maps-harvest-leads-%s.csv" % job_id[:8]
        path = download(job_id, "csv", out)
        result["file"] = path
        result["summary"] = summarise(path)
        also = getattr(args, "also", None)
        if also:
            extra = os.path.splitext(path)[0] + "." + also
            try:
                result["also_file"] = download(job_id, also, extra)
            except ApiError as exc:
                if exc.status != 403:
                    raise
                result["notes"].append(
                    "The %s download is not included in this plan (%s). The CSV has every lead."
                    % (also.upper(), exc.detail or "403")
                )
    else:
        code = EXIT_NO_LEADS
        if status == "completed":
            result["notes"].append(
                "The search finished with no leads, so no credits were used. Loosen the filters, check the business "
                "type and the place, or remember that an account is never sent the same business twice."
            )
        else:
            result["notes"].append("The search ended as %s with no leads." % status)

    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print("Search %s: %s" % (job_id, status))
        if "summary" in result:
            print_summary(result["summary"])
        if result.get("also_file"):
            print("Also saved: %s" % result["also_file"])
        for note in result["notes"]:
            print("Note: " + note)
    return code


def still_running(job_id, args):
    message = (
        "The search is still running. Nothing is lost. Check it again with: wait %s" % job_id
    )
    if args.json:
        print(json.dumps({"job_id": job_id, "status": "running", "notes": [message]}, indent=2))
    else:
        print("Search %s: still running" % job_id)
        print("Note: " + message)
    return EXIT_STILL_RUNNING


# ---------- commands ----------

def cmd_search(args):
    body = build_search(args)
    if args.dry_run:
        print(json.dumps({"method": "POST", "url": API_BASE + "/scrape", "json": body}, indent=2, ensure_ascii=False))
        return EXIT_OK
    started = api_json("POST", "/scrape", body)
    job_id = check_job_id(str(started.get("job_id", "")))
    log("Search started: %s (at most %s leads, 1 credit each)" % (job_id, body["max_total_results"]))
    if args.no_wait:
        if args.json:
            print(json.dumps({"job_id": job_id, "status": started.get("status", "queued")}, indent=2))
        else:
            print("Search %s: %s" % (job_id, started.get("status", "queued")))
            print("Note: Collect it later with: wait %s" % job_id)
        return EXIT_OK
    job, notes = wait_for(job_id, args.max_wait, expected_city_count(body))
    if job is None:
        return still_running(job_id, args)
    return finish(job_id, job, notes, args, split_list(body.get("cities")))


def cmd_wait(args):
    job_id = check_job_id(args.job_id)
    job, notes = wait_for(job_id, args.max_wait)
    if job is None:
        return still_running(job_id, args)
    return finish(job_id, job, notes, args)


def cmd_status(args):
    job = api_json("GET", "/jobs/" + check_job_id(args.job_id))
    if args.json:
        print(json.dumps(job, indent=2, ensure_ascii=False))
    else:
        print("Search %s: %s" % (args.job_id, progress_line(job)))
        if job.get("error"):
            print("Note: %s" % job["error"])
    return EXIT_OK


def cmd_download(args):
    job_id = check_job_id(args.job_id)
    out = args.out or "maps-harvest-leads-%s.%s" % (job_id[:8], args.fmt)
    try:
        path = download(job_id, args.fmt, out)
    except ApiError as exc:
        if exc.status == 403 and args.fmt != "csv":
            raise KitError(
                "The %s download is not included in this plan (%s). CSV is on every plan: use --fmt csv."
                % (args.fmt.upper(), exc.detail or "403")
            )
        raise
    print("Saved: %s" % path)
    if args.fmt == "csv":
        print_summary(summarise(path))
    return EXIT_OK


def cmd_stop(args):
    job_id = check_job_id(args.job_id)
    api_json("POST", "/scrape/%s/stop" % job_id)
    print("Search %s: stopping. The leads found so far are kept. Collect them with: wait %s" % (job_id, job_id))
    return EXIT_OK


def cmd_resume(args):
    old_id = check_job_id(args.job_id)
    started = api_json("POST", "/jobs/%s/resume" % old_id)
    job_id = check_job_id(str(started.get("job_id", "")))
    log("Continuing %s as a new search: %s" % (old_id, job_id))
    job, notes = wait_for(job_id, args.max_wait)
    if job is None:
        return still_running(job_id, args)
    return finish(job_id, job, notes, args)


def cmd_summary(args):
    if not os.path.isfile(args.file):
        raise UsageError("No such file: %s" % args.file)
    summary = summarise(args.file)
    if args.json:
        print(json.dumps(summary, indent=2, ensure_ascii=False))
    else:
        print_summary(summary)
    return EXIT_OK


def build_parser():
    parser = argparse.ArgumentParser(
        prog="mapsharvest.py",
        description="Build a local business lead list with the Maps Harvest API. "
        "Reads the API key from the %s environment variable." % KEY_ENV,
    )
    sub = parser.add_subparsers(dest="command")
    sub.required = True

    def add_output(p, also=True):
        p.add_argument("--out", help="Where to save the CSV (default: maps-harvest-leads-<id>.csv here).")
        if also:
            p.add_argument("--also", choices=("xlsx", "json"),
                           help="Save a second copy in this format, when the plan includes it.")
        p.add_argument("--max-wait", type=int, default=480, metavar="SECONDS",
                       help="Stop waiting after this long; the search keeps running (default 480).")
        p.add_argument("--json", action="store_true", help="Print the result as JSON.")

    p = sub.add_parser("search", help="Start a search, wait for it, download the CSV and summarise it.")
    p.add_argument("--query", required=True, help='Business type, for example "Dentist" or "Nail salon".')
    p.add_argument("--states", required=True,
                   help='State or region names, comma-separated, for example "Texas" or "Greater London".')
    p.add_argument("--cities", help="City names, comma-separated. Leave out to search every city in the states.")
    p.add_argument("--country", default="us",
                   help="us, uk, canada, australia, germany or egypt (default us).")
    p.add_argument("--max-leads", type=int, default=50, metavar="N",
                   help="Stop at this many leads in total. Each lead uses 1 credit (default 50).")
    p.add_argument("--max-per-city", type=int, metavar="N",
                   help="Most leads from each city (API default 60, up to about 120).")
    p.add_argument("--category", help="Keep only this exact Google Business category.")
    p.add_argument("--min-rating", type=float, metavar="STARS", help="Keep businesses rated at least this.")
    p.add_argument("--min-reviews", type=int, metavar="N", help="Keep businesses with at least this many reviews.")
    p.add_argument("--max-reviews", type=int, metavar="N", help="Keep businesses with at most this many reviews.")
    site = p.add_mutually_exclusive_group()
    site.add_argument("--no-website", action="store_true", help="Only businesses without a website.")
    site.add_argument("--has-website", action="store_true", help="Only businesses with a website.")
    phone = p.add_mutually_exclusive_group()
    phone.add_argument("--has-phone", action="store_true", help="Only businesses with a phone number.")
    phone.add_argument("--no-phone", action="store_true", help="Only businesses without a phone number.")
    p.add_argument("--name", help="A label for this search in your Maps Harvest history.")
    p.add_argument("--no-wait", action="store_true", help="Start the search and return its ID straight away.")
    p.add_argument("--dry-run", action="store_true",
                   help="Print the request that would be sent and stop. Needs no key and uses no credits.")
    add_output(p)
    p.set_defaults(func=cmd_search)

    p = sub.add_parser("wait", help="Wait for a search that was started earlier, then download and summarise it.")
    p.add_argument("job_id")
    add_output(p)
    p.set_defaults(func=cmd_wait)

    p = sub.add_parser("status", help="Show where a search is.")
    p.add_argument("job_id")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_status)

    p = sub.add_parser("download", help="Download the leads of a search.")
    p.add_argument("job_id")
    p.add_argument("--fmt", choices=("csv", "xlsx", "json"), default="csv")
    p.add_argument("--out")
    p.set_defaults(func=cmd_download)

    p = sub.add_parser("stop", help="Stop a running search. The leads found so far are kept.")
    p.add_argument("job_id")
    p.set_defaults(func=cmd_stop)

    p = sub.add_parser("resume", help="Continue a stopped, failed or interrupted search as a new one.")
    p.add_argument("job_id")
    add_output(p)
    p.set_defaults(func=cmd_resume)

    p = sub.add_parser("summary", help="Summarise a Maps Harvest CSV file that is already on disk.")
    p.add_argument("file")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_summary)
    return parser


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except (ValueError, OSError):
                pass
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except KitError as exc:
        log("Error: %s" % exc)
        return exc.exit_code
    except KeyboardInterrupt:
        log("Stopped waiting. A search that was started keeps running on Maps Harvest.")
        return 130


if __name__ == "__main__":
    sys.exit(main())
