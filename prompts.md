# 15 prompts for the Maps Harvest connector

Copy one into Claude after adding the connector ([how to add it](README.md#claude-connector)). Swap the city and the business type for your own.

What to expect: the connector answers from samples of common business types in major cities of the United States, United Kingdom, Canada, Australia, Germany and Egypt. It returns market figures and up to 10 example businesses, with phone numbers masked. If a city or business type is not covered, it tells you what is. When you want the complete list with phone numbers, run the same search with the [skill](skills/maps-harvest-leads) or the [API](README.md#curl-python-node).

## Web designers: businesses with no website

1. **Names to pitch**

   > Find hair salons in Houston that have no website. List their names, ratings and review counts, and tell me which three look the most established.

2. **Which city to work**

   > What share of plumbers in Birmingham in the UK have no website? Compare it with Manchester and tell me which city is the better place to offer websites.

3. **Which trade to work**

   > I build websites for trades. Check electricians, landscapers and roofing contractors in Dallas and rank them by the share that has no website.

4. **A first message**

   > Show me roofing contractors in Dallas without a website, then draft a short, friendly first message I could send to the best rated one. Mention their rating, not their lack of a website, in the first line.

5. **A new city**

   > Which business types do you cover in Toronto? For dentists and real estate agencies there, tell me which has the larger share without a website.

## Agencies: sizing up a market

6. **A pitch in four lines**

   > Give me a market snapshot of medical spas in Los Angeles: average rating, typical review count, share showing a phone number and share without a website. Sum it up in four lines for a client pitch.

7. **Three cities side by side**

   > Compare gyms in Sydney, Melbourne and Brisbane on average rating, typical review count and share without a website. Put it in a table.

8. **What a client is up against**

   > I run marketing for chiropractors. Take a snapshot of chiropractors in Denver and tell me what a new clinic there is up against.

9. **A paragraph for a proposal**

   > Which cities do you cover for law firms? Take Chicago and summarise the market in one short paragraph I can paste into a proposal.

## Local SEO audits

10. **A review target for a client**

    > My client is a veterinarian in London. What are the average rating and the typical review count for veterinarians there? How many reviews would put my client above the typical one?

11. **Audit prospects**

    > Take a snapshot of HVAC contractors in Austin. Among the example businesses, which have a good rating but few reviews? Those are my audit prospects.

12. **Where a new business can stand out**

    > Compare house cleaning services in Houston and Seattle on typical review count. In which city is it easier for a new business to stand out?

## Cold calling lists

13. **Is this market worth a list?**

    > I am planning a cold calling campaign to auto repair shops in Phoenix. What share shows a phone number, and what share has no website? Is this market worth a full list?

14. **Two markets, one choice**

    > Snapshot coffee shops in Berlin and restaurants in Cairo. Which market has the larger share of businesses showing a phone number?

15. **A script before the list**

    > Find car detailing services in Houston with no website and write me a five-line call script for offering them a simple one-page site.

## From a snapshot to the full list

Once a market looks right, get every lead with phone numbers. In Claude Code, with the skill installed:

> Find 100 car detailing services in Houston, Texas with a phone number and no website.

Your first 50 leads are on us. [Create your account](https://www.mapsharvest.com/signup?utm_source=github&utm_medium=kit&utm_campaign=maps-harvest-kit).
