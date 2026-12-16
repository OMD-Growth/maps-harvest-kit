#!/usr/bin/env bash
# Find local businesses with a phone number and no website.
#
# Starts a Maps Harvest search, waits for it and saves the leads as leads.csv.
# Needs bash and curl. Nothing else to install.
#
#   export MAPSHARVEST_API_KEY=your_key
#   bash find-leads.sh
#
# Each lead uses 1 credit. API reference: https://www.mapsharvest.com/docs?utm_source=github&utm_medium=kit&utm_campaign=maps-harvest-kit

set -u

API_BASE="https://api.mapsharvest.com"
OUTPUT="leads.csv"

# Your search. Field names are the API's own (POST /scrape).
#   query              business type, as you would type it into Google Maps
#   country            us, uk, canada, australia, germany or egypt
#   states             one or more states or regions, comma-separated
#   cities             optional: remove it to search every city in the states
#   exclude_website    only businesses without a website
#   require_phone      only businesses with a phone number
#   max_total_results  stop at this many leads in total
SEARCH='{
  "query": "Nail salon",
  "country": "us",
  "states": "Ohio",
  "cities": "Columbus",
  "exclude_website": true,
  "require_phone": true,
  "max_total_results": 25,
  "name": "Kit example: nail salons in Columbus"
}'

fail() { echo "Error: $1" >&2; exit 1; }

command -v curl >/dev/null 2>&1 || fail "curl is not installed."

KEY="${MAPSHARVEST_API_KEY:-}"
[ -n "$KEY" ] || fail "MAPSHARVEST_API_KEY is not set. Create a key in the Maps Harvest dashboard (Integrations, API access) and set it in your shell."

# Read one value out of a small JSON answer without extra tools.
json_string() { printf '%s' "$2" | sed -n 's/.*"'"$1"'"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' | head -n 1; }
json_number() { printf '%s' "$2" | sed -n 's/.*"'"$1"'"[[:space:]]*:[[:space:]]*\([0-9][0-9]*\).*/\1/p' | head -n 1; }

# call METHOD PATH [JSON]: sets STATUS (000 when there was no answer) and BODY.
call() {
  local out
  if [ -n "${3:-}" ]; then
    out=$(curl -sS --max-time 120 -X "$1" "$API_BASE$2" \
      -H "Authorization: Bearer $KEY" \
      -H "Content-Type: application/json" \
      -d "$3" -w '\n%{http_code}' 2>/dev/null)
  else
    out=$(curl -sS --max-time 120 -X "$1" "$API_BASE$2" \
      -H "Authorization: Bearer $KEY" \
      -w '\n%{http_code}' 2>/dev/null)
  fi
  STATUS="${out##*$'\n'}"
  BODY="${out%$'\n'*}"
  [ -n "$STATUS" ] || STATUS="000"
}

# One plain line for an error answer. Errors carry a JSON "detail".
explain() {
  local detail hint
  detail=$(json_string detail "$BODY")
  case "$STATUS" in
    000) hint="Could not reach the Maps Harvest API" ;;
    401) hint="Maps Harvest did not accept the API key. Check MAPSHARVEST_API_KEY" ;;
    402) hint="This account has no credits left" ;;
    429) hint="A search is already running on this account (one at a time)" ;;
    503) hint="Searches are paused for maintenance. Nothing was started" ;;
    *)   hint="Maps Harvest answered $STATUS" ;;
  esac
  if [ -n "$detail" ]; then echo "$hint: $detail"; else echo "$hint"; fi
}

# 1. Start the search.
call POST /scrape "$SEARCH"
[ "$STATUS" = "200" ] || fail "$(explain)"
JOB=$(json_string job_id "$BODY")
[ -n "$JOB" ] || fail "The answer had no job_id."
echo "Search started: $JOB"

# 2. Check it every 5 seconds while it is working. A 5xx or no answer means
#    the API is restarting, so that is retried for up to a minute.
TRIES=0
while true; do
  call GET "/jobs/$JOB"
  case "$STATUS" in
    200) TRIES=0 ;;
    000|5*) TRIES=$((TRIES + 1))
            [ "$TRIES" -le 12 ] || fail "$(explain)"
            sleep 5
            continue ;;
    *) fail "$(explain)" ;;
  esac
  JOB_STATUS=$(json_string status "$BODY")
  ROWS=$(json_number rows_written "$BODY")
  echo "  $JOB_STATUS: ${ROWS:-0} leads"
  case "$JOB_STATUS" in
    queued|running|stopping) sleep 5 ;;
    *) break ;;   # completed, stopped, failed or interrupted
  esac
done

[ "${ROWS:-0}" -gt 0 ] || fail "The search ended as $JOB_STATUS with no leads. $(json_string error "$BODY")"

# 3. Download the CSV. A search that ended early keeps the leads it found.
CODE=$(curl -sS --max-time 120 "$API_BASE/jobs/$JOB/download?fmt=csv" \
  -H "Authorization: Bearer $KEY" -o "$OUTPUT" -w '%{http_code}' 2>/dev/null)
[ "$CODE" = "200" ] || { rm -f "$OUTPUT"; STATUS="${CODE:-000}"; BODY=""; fail "$(explain)"; }
echo "Saved $ROWS leads to $OUTPUT ($JOB_STATUS)"
[ "$JOB_STATUS" != "interrupted" ] || echo "The search was interrupted. Continue it with POST /jobs/$JOB/resume."
