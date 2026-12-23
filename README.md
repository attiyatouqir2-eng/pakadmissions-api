## Running

    python scraper.py          # collect fresh data
    python check.py            # run checks
    uvicorn api:app --reload   # start API, open /docs

Endpoints: `/universities`, `/universities/{slug}`, `/filters`

GitHub Actions refreshes the data daily around 1 AM Pakistan time.
Run `git pull` to get the latest data.