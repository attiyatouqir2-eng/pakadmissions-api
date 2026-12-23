## Running

    python scraper.py          # collect fresh data
    python check.py            # run checks
    uvicorn api:app --reload   # start API, open /docs

Endpoints: `/universities`, `/universities/{slug}`, `/filters`

GitHub Actions refreshes the data daily around 1 AM Pakistan time.
Run `git pull` to get the latest data.


## Docker

    docker compose up --build                             # start everything
    docker compose exec worker python scheduler.py now    # scrape now (second terminal)
    docker compose down                                   # stop