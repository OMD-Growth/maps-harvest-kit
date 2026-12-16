---
name: maps-harvest-leads
description: Build a local business lead list from Google Maps with the Maps Harvest API. Runs a search for a business type in a city, state or region, applies filters (no website, has phone, minimum rating, review counts), waits for it, downloads the CSV and summarises it. Use when the user asks for local business leads, a cold calling list, businesses without a website, or prospects in a named place.
---

# Maps Harvest leads

Turn a request such as "40 dentists in Austin with a phone number and no website" into a CSV file of leads and a short summary.

Everything goes through one helper script in this skill's folder: `scripts/mapsharvest.py`. It uses only the Python standard library, so there is nothing to install. Run it with `python3` (on Windows, `python`).

## The API key

The helper reads the key from the `MAPSHARVEST_API_KEY` environment variable.

- Never ask the user to paste the key into the chat, never print it, and never write it to a file.
- If the helper says the key is not set, tell the user to create one in the Maps Harvest dashboard under Integrations, API access, set it in their own shell (`export MAPSHARVEST_API_KEY=...`), and start again. New accounts: https://www.mapsharvest.com/signup?utm_source=github&utm_medium=kit&utm_campaign=maps-harvest-kit

## Step 1: pin down the search

You need four things. Ask only for what is missing.

1. **Business type.** One type, as it would be typed into Google Maps: "Dentist", "Nail salon", "Roofing contractor".
2. **Place.** A country, one or more states or regions, and optionally cities. `--states` is required and takes full names ("Texas", "Greater London"). `--cities` is optional. `--country` is one of `us`, `uk`, `canada`, `australia`, `germany`, `egypt` and defaults to `us`.
3. **Filters.** Any of: no website, has a website, has a phone number, no phone number, minimum rating, minimum reviews, maximum reviews. There is no maximum rating filter.
4. **How many leads.** `--max-leads` is a hard stop. Each lead uses 1 credit, so this is also the most the search can cost. The default is 50. Never raise it without the user saying so.

Before spending credits, say in one line what you are about to run and the most credits it can use. If the user already gave a number, go ahead.

To see the exact request without sending it, add `--dry-run`. It needs no key and uses no credits.

## Step 2: run it

```bash
python3 scripts/mapsharvest.py search \
  --query "Dentist" \
  --country us --states "Texas" --cities "Austin" \
  --no-website --has-phone \
  --max-leads 40 \
  --out leads/dentists-austin.csv
```

The helper starts the search, checks it every 5 seconds, downloads the CSV when it ends and prints a summary. Progress goes to stderr and the result to stdout. Add `--json` to get the result as JSON.

All search options:

| Option | Meaning |
| --- | --- |
| `--query` | Business type. Required. |
| `--states` | States or regions, comma-separated. Required. |
| `--cities` | Cities, comma-separated. Leave out to search every city in the states. |
| `--country` | `us`, `uk`, `canada`, `australia`, `germany` or `egypt`. |
| `--max-leads` | Stop at this many leads in total. Default 50. |
| `--max-per-city` | Most leads from each city. The API default is 60. |
| `--no-website` / `--has-website` | Only businesses without, or with, a website. |
| `--has-phone` / `--no-phone` | Only businesses with, or without, a phone number. |
| `--min-rating` | Lowest rating to keep, 0 to 5. |
| `--min-reviews` / `--max-reviews` | Review count range to keep. |
| `--category` | Keep only this exact Google Business category name. |
| `--name` | A label for the search in the user's Maps Harvest history. |
| `--also xlsx` or `--also json` | Save a second copy in that format, when the plan includes it. |
| `--max-wait` | Seconds to wait before handing back control. Default 480. |

## Step 3: report

Tell the user:

- where the file is and how many leads it holds
- the counts that matter for their job: with a phone number, without a website, average rating
- anything in a `Note:` line, in plain words
- three to five example rows by name, city and rating

Do not paste the whole file or lists of phone numbers into the chat. The file is the deliverable. If the user wants a different cut (only the best rated, grouped by city), read the CSV and work from it.

To summarise a file that is already on disk: `python3 scripts/mapsharvest.py summary path/to/file.csv`

## When something else happens

| What you see | What to do |
| --- | --- |
| Exit code 3, "still running" | The search is fine and keeps going. Run `python3 scripts/mapsharvest.py wait <id>` to collect it. Do not start it again. |
| Exit code 4, no leads | Nothing was found, so no credits were used. Suggest loosening a filter or checking the place name. An account is never sent the same business twice, so a repeat of an old search can come back empty. |
| "No city name matched" | The city was not recognised, so the helper stopped the search before it covered the whole state. Check the spelling, or ask whether the user wants the whole state. |
| "did not accept the API key" | The key is wrong or was revoked. The user fixes `MAPSHARVEST_API_KEY`. |
| "no credits left" | The user tops up or picks a plan. Do not retry. |
| "A search is already running" | Every account runs one search at a time. Wait for it, or stop it with `stop <id>` if the user asks. |
| "paused for maintenance" | Nothing was started. Try again later. |
| Status `stopped`, `failed` or `interrupted` | The leads found so far are kept and were downloaded. `python3 scripts/mapsharvest.py resume <id>` continues it as a new search. |
| A `Note:` about a format not in the plan | The CSV has every lead. CSV is on every plan. |

Other commands: `status <id>`, `download <id> --fmt csv|xlsx|json`, `stop <id>`.

## Rules

- One search at a time. Never start a second one to "speed things up".
- Never run a search the user did not ask for, and never widen one (more states, a higher `--max-leads`) on your own.
- Keep lead files out of git. They are the user's data.
- Send the key only through the helper. Do not call the API with the key in a command line you write yourself, where it would land in shell history.
- The API reference is at https://www.mapsharvest.com/docs?utm_source=github&utm_medium=kit&utm_campaign=maps-harvest-kit if you need a setting the helper does not expose.
