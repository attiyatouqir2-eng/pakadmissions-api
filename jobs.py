import scraper


def refresh_data(max_pages: int = 100):
    """Entry point for the RQ worker. Importing this file runs nothing."""
    return scraper.scrape(max_pages=max_pages)