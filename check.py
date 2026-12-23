"""Run after scraper.py:  python check.py   (the server does not need to be running)"""
import json
from datetime import datetime
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient

import api

data = json.loads(api.DATA.read_text(encoding="utf-8"))
client = TestClient(api.app)
today = datetime.now(ZoneInfo("Asia/Karachi")).date().isoformat()
shown = client.get("/universities").json()


def check(title, problems):
    print("PASS" if not problems else "FAIL", "-", title)
    for problem in list(problems)[:5]:
        print("       ", problem)


every = [(u, a) for u in data for a in u["admissions"]]
print(f"Saved: {len(data)} universities, {len(every)} admissions. Shown by API: {len(shown)}")
check("No university without admissions", [u["name"] for u in data if not u["admissions"]])
check("Every admission has a deadline", [u["name"] for u, a in every if not a["deadline"]])
check("Every admission has programs", [u["name"] for u, a in every if not a["programs"]])
check("City, province and sector filled",
      [u["name"] for u in data if not (u["city"] and u["province"] and u["sector"])])
check("No &amp; in names", [u["name"] for u in data if "&amp;" in u["name"]])
check("No repeated programs",
      [u["name"] for u, a in every
       if len({(p["name"], p["level"]) for p in a["programs"]}) != len(a["programs"])])
check("No past deadlines in API",
      [u["name"] for u in shown for a in u["admissions"] if a["deadline"] < today])

for key, value in [("province", "punjab"), ("city", "Lahore"), ("sector", "private"),
                   ("level", "bachelor"), ("program", "computer science"),
                   ("discipline", "General")]:
    count = len(client.get("/universities", params={key: value}).json())
    check(f"Filter {key}={value} gives {count} results", [] if count else ["nothing found"])

check("Unknown university gives 404",
      [] if client.get("/universities/abc").status_code == 404 else ["wrong status"])
for word in ["NUST", "Swabi", "Bahawalnagar"]:
    check(f"{word} is in the data", [] if any(word in u["name"] for u in data) else ["missing"])
