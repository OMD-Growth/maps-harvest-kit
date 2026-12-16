# Maps Harvest Kit

**Find local businesses with no website, in almost every country, from Claude, n8n or one API call.**

Maps Harvest turns any Google Maps search into a list of leads. This kit is the working code around it: a Claude Code skill, runnable curl, Python and Node examples, n8n and Make workflows, and ready prompts for the Maps Harvest connector. Everything here is MIT licensed, and none of it needs a package install.

Your first 50 leads are on us. [Create your account](https://www.mapsharvest.com/signup?utm_source=github&utm_medium=kit&utm_campaign=maps-harvest-kit), no card needed.

## Pick your route

| You work in | Start with | What you get |
| --- | --- | --- |
| Claude Code | [skills/maps-harvest-leads](skills/maps-harvest-leads) | Ask for leads in plain words, get a CSV and a summary |
| Claude | [The connector](#claude-connector) and [prompts.md](prompts.md) | Market snapshots and names of businesses with no website, in the chat |
| A terminal | [examples/curl](examples/curl/find-leads.sh) | One bash file, only curl needed |
| Python | [examples/python](examples/python/find_leads.py) | One file, standard library only |
| Node | [examples/node](examples/node/find-leads.mjs) | One file, built-in fetch |
| n8n | [workflows](workflows) | Three importable workflows and a community node |
| Make | [workflows](workflows) | One importable blueprint |

## What a search gives you

One row per business, up to 23 columns. A few of them:

| Name | Phone Number | City | Rating | Review Count | Website |
| --- | --- | --- | --- | --- | --- |
| Example Nail Studio | (614) 555-0142 | Columbus | 4.8 | 212 | |
| Sample Street Nails | (614) 555-0117 | Columbus | 4.4 | 57 | |
| Demo Nails and Spa | (614) 555-0199 | Columbus | 4.6 | 131 | |

A sample file is in [examples/sample-leads.csv](examples/sample-leads.csv).

## Get a key

1. [Create your account](https://www.mapsharvest.com/signup?utm_source=github&utm_medium=kit&utm_campaign=maps-harvest-kit).
2. In the dashboard, open **Integrations**, then **API access**, and create a key. It starts with `mh_live_`.
3. Put it in your shell. Nothing in this kit stores it.

```bash
export MAPSHARVEST_API_KEY=your_key
```

The API is on every plan, Free included.

## Claude Code skill

```bash
git clone https://github.com/OMD-Growth/maps-harvest-kit.git
mkdir -p ~/.claude/skills
cp -r maps-harvest-kit/skills/maps-harvest-leads ~/.claude/skills/
```

Then ask Claude Code:

> Find 40 dentists in Austin, Texas with a phone number and no website.

The skill runs the search, waits, saves the CSV and tells you what is in it. It asks before it spends credits when you gave no number, and it never raises the number on its own.

The skill's helper is also a small command line tool. Two commands work before you have a key:

```bash
# Print the exact request a search would send. Uses no credits.
python skills/maps-harvest-leads/scripts/mapsharvest.py search \
  --query "Dentist" --states "Texas" --cities "Austin" \
  --no-website --has-phone --max-leads 40 --dry-run

# Summarise a lead file.
python skills/maps-harvest-leads/scripts/mapsharvest.py summary examples/sample-leads.csv
```

With a key, drop `--dry-run`. Other commands: `wait`, `status`, `download`, `stop`, `resume`.

## curl, Python, Node

Each example is one complete file that starts a search, waits for it and saves `leads.csv`. Edit the search at the top, then:

```bash
bash examples/curl/find-leads.sh
python examples/python/find_leads.py
node examples/node/find-leads.mjs
```

The whole flow is three calls:

```bash
# 1. Start a search
curl -X POST https://api.mapsharvest.com/scrape \
  -H "Authorization: Bearer $MAPSHARVEST_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"query":"Nail salon","states":"Ohio","cities":"Columbus","exclude_website":true,"require_phone":true,"max_total_results":25}'
# {"job_id":"...","status":"queued"}

# 2. Check it until the status is no longer queued, running or stopping
curl https://api.mapsharvest.com/jobs/JOB_ID \
  -H "Authorization: Bearer $MAPSHARVEST_API_KEY"

# 3. Download the leads
curl "https://api.mapsharvest.com/jobs/JOB_ID/download?fmt=csv" \
  -H "Authorization: Bearer $MAPSHARVEST_API_KEY" -o leads.csv
```

## Claude connector

The Maps Harvest connector is a remote MCP server at `https://www.mapsharvest.com/mcp`. You sign in with your Maps Harvest account.

- **Claude:** it can be added as a custom connector from [mapsharvest.com/connector](https://www.mapsharvest.com/connector?utm_source=github&utm_medium=kit&utm_campaign=maps-harvest-kit).
- **Claude Code:** `claude mcp add --transport http maps-harvest https://www.mapsharvest.com/mcp`, then run `/mcp` and sign in.
- Any other app that supports remote MCP servers over Streamable HTTP, with OAuth sign-in, can use the same URL.

It has three read-only tools:

| Tool | What it answers |
| --- | --- |
| `get_local_market_snapshot` | One business type in one city: average rating, typical review count, share without a website, share showing a phone number, and up to 10 example businesses |
| `find_businesses_without_website` | Up to 10 businesses of one type in one city whose listing shows no website |
| `list_available_markets` | Which business types and cities have snapshots |

The connector works from samples of common business types in major cities of the United States, United Kingdom, Canada, Australia, Germany and Egypt, and it masks phone numbers. It is for sizing up a market in the chat. For the complete list with phone numbers, run a search with the skill or the API.

[prompts.md](prompts.md) has 15 prompts to copy.

## n8n and Make

The [workflows](workflows) folder has three n8n workflows (leads to Google Sheets, no-website leads with an AI written opener, new businesses every week) and one Make blueprint (leads to a Google Sheet), with import steps. There is also a community node for n8n: [n8n-nodes-mapsharvest](https://www.npmjs.com/package/n8n-nodes-mapsharvest).

## Search settings

The body of `POST /scrape`. Only `query` and `states` are required.

| Setting | Type | Meaning |
| --- | --- | --- |
| `query` | string | Business type, as you would type it into Google Maps |
| `states` | string | State or region names, comma-separated |
| `country` | string | `us`, `uk`, `canada`, `australia`, `germany` or `egypt`. Default `us` |
| `cities` | string | City names, comma-separated. Leave out to search every city in the states |
| `max_total_results` | integer | Stop at exactly this many leads in total |
| `max_results_per_city` | integer | Most leads from each city. Default 60, up to about 120 |
| `exclude_website` | boolean | `true` keeps only businesses without a website |
| `require_website` | boolean | `true` keeps only businesses with a website |
| `require_phone` | boolean | `true` keeps only businesses with a phone number |
| `exclude_phone` | boolean | `true` keeps only businesses without a phone number |
| `min_rating` | number | Keep businesses rated at least this |
| `min_reviews` | integer | Keep businesses with at least this many reviews |
| `max_reviews` | integer | Keep businesses with at most this many reviews |
| `category_filter` | string | Keep only this exact Google Business category name |
| `fields` | string | Field keys, comma-separated, to choose your own columns. Leave out for every column your plan includes |
| `webhook_url` | string | A URL to send the leads to. Set `webhook_trigger` to `completed` to send them when the search finishes |
| `name` | string | A label for the search, up to 200 characters |

The rest, and every endpoint, is in the [API reference](https://www.mapsharvest.com/docs?utm_source=github&utm_medium=kit&utm_campaign=maps-harvest-kit).

### Filters at a glance

| You want | Send |
| --- | --- |
| No website | `"exclude_website": true` |
| Has a phone number | `"require_phone": true` |
| Rated 4 or higher | `"min_rating": 4` |
| At least 20 reviews | `"min_reviews": 20` |
| At most 50 reviews | `"max_reviews": 50` |

There is no maximum rating filter.

## The 23 fields

| Column in the file | Field key | Holds |
| --- | --- | --- |
| Query | `query` | The search that found the business |
| Name | `name` | Business name |
| Category | `category` | Google Business category |
| Phone Number | `phone` | Phone number |
| Address | `address` | Full address |
| City | `city` | City |
| State | `state` | State or region |
| Latitude | `latitude` | Latitude |
| Longitude | `longitude` | Longitude |
| Rating | `rating` | Star rating |
| Review Count | `review_count` | Number of reviews |
| Plus Code | `plus_code` | Plus code |
| Website | `website` | Website address |
| Website Domain | `website_domain` | Website domain |
| Google Maps URL | `google_maps_url` | Link to the listing |
| Description | `description` | Business description |
| Hours | `hours` | Opening hours |
| Price Level | `price_level` | Price level |
| Temporarily Closed | `temporarily_closed` | Whether the listing is marked temporarily closed |
| Review Breakdown | `review_breakdown` | Reviews by star |
| Last Updated By Owner | `last_updated_by_owner` | When the owner last updated the listing |
| Service Options | `service_options` | Service options |
| Scraped At | `scraped_at` | When the row was collected |

Free, Growth and Scale include all 23. Starter includes 16: the 23 without Description, Hours, Price Level, Temporarily Closed, Review Breakdown, Last Updated By Owner and Service Options. A column that is not in your plan is left out of the file and named in the search's `dropped_fields`. `GET /fields` returns this list and needs no key.

## How a search runs

- A search is a job. `POST /scrape` returns a `job_id`; `GET /jobs/{id}` returns its `status`, `rows_written`, `cities_done` and `cities_total`.
- It is working while the status is `queued`, `running` or `stopping`. `completed`, `stopped`, `failed` and `interrupted` are final.
- A search that ends early keeps the leads it found. `POST /jobs/{id}/resume` continues it as a new search.
- `POST /scrape/{id}/stop` stops a running search.
- Download with `GET /jobs/{id}/download?fmt=csv`. CSV is on every plan, XLSX from Starter, JSON from Growth. Free has all three.
- Errors come back as JSON with a `detail` message: `401` for a bad key, `402` when the account has no credits, `429` when a search is already running.

## Good to know

- 1 credit is 1 lead, whatever fields you take. A search never collects more leads than you have credits.
- Every account runs one search at a time.
- Your account is never sent the same business twice, so repeating a search returns only businesses you have not had.
- A city gives up to about 120 results.
- There is no email column in the results.
- If none of the names in `cities` match, the search covers every city in the states you gave. Send `max_total_results` every time, so a typo cannot use more credits than you meant. The skill's helper stops such a search for you.
- Webhooks are on Free, Growth, Scale and Enterprise, not on Starter.
- Maps Harvest covers almost every country. The API reference lists six values for `country`; searches anywhere else start from the dashboard.

## Pricing

Paid plans from $19 a month: Starter with 1,000 credits is $19 a month, Growth with 5,000 credits is $49 a month and Scale with 20,000 credits is $128 a month. Need one list? Buy credits once, from 100 credits, at $0.020 a credit without a plan. [See pricing](https://www.mapsharvest.com/pricing?utm_source=github&utm_medium=kit&utm_campaign=maps-harvest-kit).

## More

- [docs/faq.md](docs/faq.md): keys, credits, formats, plans, errors
- [prompts.md](prompts.md): 15 prompts for the connector
- [workflows](workflows): n8n and Make files
- [API reference](https://www.mapsharvest.com/docs?utm_source=github&utm_medium=kit&utm_campaign=maps-harvest-kit)

Found a mistake in an example? Open an issue or a pull request.

## License

[MIT](LICENSE)
