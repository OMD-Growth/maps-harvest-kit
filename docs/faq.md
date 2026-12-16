# FAQ

## Accounts and keys

**Do I need an account?**
Yes. The API needs a key from your account, and the connector asks you to sign in with your Maps Harvest account. Your first 50 leads are on us. [Create your account](https://www.mapsharvest.com/signup?utm_source=github&utm_medium=kit&utm_campaign=maps-harvest-kit).

**Where do I get an API key?**
In the dashboard, open Integrations, then API access, and create a key. It starts with `mh_live_`. An account can hold up to 10 keys.

**Is the API on my plan?**
Yes. The API is on every plan, Free included.

**How does this kit handle my key?**
Every script reads it from the `MAPSHARVEST_API_KEY` environment variable and sends it only to `api.mapsharvest.com`, in the `Authorization` header. Nothing prints it or writes it to disk, and the Python and Node code refuses redirects so the key cannot travel to another host. No file in this repository contains a key.

## Credits and cost

**What does a lead cost?**
1 credit is 1 lead, whatever fields you take.

**How do I cap what a search can use?**
Send `max_total_results`. The search stops at exactly that many leads. A search also never collects more leads than you have credits.

**What happens when I run out of credits?**
Starting a search returns `402`. Top up or pick a plan on the [pricing page](https://www.mapsharvest.com/pricing?utm_source=github&utm_medium=kit&utm_campaign=maps-harvest-kit).

**What do the paid plans cost?**
Paid plans from $19 a month: Starter with 1,000 credits is $19 a month, Growth with 5,000 credits is $49 a month and Scale with 20,000 credits is $128 a month. You can also buy credits once, from 100 credits, at $0.020 a credit without a plan.

## Searches

**Why did I get fewer leads than I asked for?**
Three usual reasons. Your filters removed the rest. The city ran out: a city gives up to about 120 results. Or your account already had those businesses: an account is never sent the same business twice.

**Why did a search I ran before come back empty?**
For the same reason. Repeating a search returns only businesses your account has not had. No leads means no credits used.

**Can I run two searches at once?**
No. Every account runs one search at a time. Starting a second one returns `429`.

**I misspelt a city. What happens?**
If none of the names in `cities` match a city in the states you gave, the search covers every city in those states. That is why every example in this kit sends `max_total_results`. The skill's helper notices this and stops the search.

**A search ended as stopped, failed or interrupted. Did I lose the leads?**
No. It keeps the leads it found, and you can download them. `POST /jobs/{id}/resume` continues it as a new search with a new ID.

**Which countries can I search?**
Maps Harvest covers almost every country. The API reference lists six values for `country`: `us`, `uk`, `canada`, `australia`, `germany` and `egypt`. Searches anywhere else start from the dashboard.

**Can I filter by a maximum rating?**
No. The rating filter is a minimum. Review count has both a minimum and a maximum.

## Files and fields

**Which file formats can I download?**
CSV on every plan, XLSX from Starter, JSON from Growth. Free has all three. Asking for a format that is not in your plan returns `403`; the CSV always has every lead.

**Which columns do I get?**
Up to 23, listed in the [README](../README.md#the-23-fields). Free, Growth and Scale include all 23, and Starter includes 16.

**Is there an email column?**
No. The results have no email column.

**Why do some cells start with an apostrophe?**
A cell that a spreadsheet could read as a formula is written with a leading apostrophe, so it opens as plain text. The skill's helper removes it when it prints a summary.

**Can the leads be sent to my own URL?**
Yes. Send `webhook_url` and set `webhook_trigger` to `completed`, and the leads are sent when the search finishes. Webhooks are on Free, Growth, Scale and Enterprise, not on Starter.

## Connector, n8n, Make, Zapier

**What is the difference between the connector and the API?**
The connector answers questions in a chat from samples: market figures and up to 10 example businesses, with phone numbers masked, for common business types in major cities of six countries. The API runs your own search and gives you the file with every lead.

**n8n: the workflows or the community node?**
Either. The workflows in this kit use plain HTTP Request steps, so they import into any n8n. The community node, `n8n-nodes-mapsharvest`, gives you the same calls as a Maps Harvest node. Both use the same API and the same key.

**Is there a Zapier app?**
Not yet. Until then, a Zapier webhook step can call the same API.

## This kit

**What do I need installed?**
Python 3.8 or newer for the skill and the Python example, Node 18 or newer for the Node example, bash and curl for the curl example. No packages.

**Can I try anything without a key?**
Yes. `mapsharvest.py search ... --dry-run` prints the request a search would send, and `mapsharvest.py summary examples/sample-leads.csv` summarises the sample file.

**Something in an example is wrong.**
Open an issue or a pull request in this repository. For your account or billing, write to support@mapsharvest.com.
