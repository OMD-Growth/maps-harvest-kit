# Workflows

Four ready workflows for n8n and Make. They are the same files Maps Harvest offers on its [integrations page](https://www.mapsharvest.com/integrations?utm_source=github&utm_medium=kit&utm_campaign=maps-harvest-kit), copied here unchanged. None of them holds a key or a credential: you add your own after importing.

| File | Tool | What it does |
| --- | --- | --- |
| [n8n-google-maps-leads-to-google-sheets.json](n8n-google-maps-leads-to-google-sheets.json) | n8n | Runs a search for one business type and place, checks it every 30 seconds, then adds each lead as a row in Google Sheets. |
| [n8n-no-website-leads-with-ai-opener.json](n8n-no-website-leads-with-ai-opener.json) | n8n | Finds businesses with a phone number and no website, has an AI model write a one-sentence opener for each, and saves them to Google Sheets. Needs OpenAI or any other chat model. |
| [n8n-new-businesses-weekly-to-google-sheets.json](n8n-new-businesses-weekly-to-google-sheets.json) | n8n | Runs every Monday at 8:00 and adds only the businesses your account has not had before. |
| [make-google-maps-leads-to-google-sheet.json](make-google-maps-leads-to-google-sheet.json) | Make | Runs a search and saves the leads to Google Drive as a new Google Sheet. |

## Before you import

1. [Create your Maps Harvest account](https://www.mapsharvest.com/signup?utm_source=github&utm_medium=kit&utm_campaign=maps-harvest-kit). Your first 50 leads are on us.
2. In the dashboard, open **Integrations**, then **API access**, and create a key. It starts with `mh_live_`.

## Import into n8n

1. Add a **Header Auth** credential. Name: `Authorization`. Value: `Bearer ` followed by your key.
2. Open a new workflow, open the menu and choose **Import from File**, then pick one of the n8n files above.
3. Pick your credential in the three Maps Harvest steps.
4. Set your search in the **Your search** step: business type, place, filters and the most leads you want.
5. Connect Google Sheets and run the workflow.

## Import into Make

1. Create a new scenario, open the **three-dot menu** at the bottom and choose **Import Blueprint**, then pick the Make file above.
2. Open the first module, **Set multiple variables**. Paste your key into `api_key` and set your search.
3. Open the Google Drive module, connect your Google account and choose a folder if you want one.
4. Click **Run once**.

## Prefer a node to HTTP steps?

The n8n workflows above use plain HTTP Request steps, so they work on any n8n. There is also a community node, [n8n-nodes-mapsharvest](https://www.npmjs.com/package/n8n-nodes-mapsharvest): in n8n open **Settings**, then **Community Nodes**, choose **Install** and enter `n8n-nodes-mapsharvest`. It adds a Maps Harvest node (start a search, get its status, get its leads, list searches, stop a search) and a **Search Finished** trigger. Source: [OMD-Growth/n8n-nodes-mapsharvest](https://github.com/OMD-Growth/n8n-nodes-mapsharvest).

Every search setting is in the [API reference](https://www.mapsharvest.com/docs?utm_source=github&utm_medium=kit&utm_campaign=maps-harvest-kit).
