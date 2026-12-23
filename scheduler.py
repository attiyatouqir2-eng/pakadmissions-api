"""Queues the scrape at 1 AM Pakistan time.  `python scheduler.py now` queues it at once."""
import os
import sys
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from redis import Redis
from rq import Queue

PKT = ZoneInfo("Asia/Karachi")


def seconds_until_1am(now):
    next_run = now.replace(hour=1, minute=0, second=0, microsecond=0)
    if next_run <= now:
        next_run += timedelta(days=1)
    return (next_run - now).total_seconds()


def enqueue():
    queue = Queue("admissions", connection=Redis.from_url(os.environ["REDIS_URL"]))
    job = queue.enqueue("jobs.refresh_data", job_timeout=3600)
    print(f"Queued scrape job {job.id}", flush=True)


if __name__ == "__main__":
    if sys.argv[1:] == ["now"]:
        enqueue()
    else:
        while True:
            wait = seconds_until_1am(datetime.now(PKT))
            print(f"Next scrape in {wait / 3600:.1f} hours", flush=True)
            time.sleep(wait)
            enqueue()
