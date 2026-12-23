"""Run: uvicorn api:app --reload   then open http://127.0.0.1:8000/docs"""
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from fastapi import FastAPI, HTTPException

app = FastAPI(title="PakAdmissions API")
DATA = Path(__file__).parent / "data" / "admissions.json"


def load():
    """Read the saved data and drop admissions whose deadline has passed."""
    if not DATA.exists():
        raise HTTPException(503, "No data yet. Run scraper.py first.")
    today = datetime.now(ZoneInfo("Asia/Karachi")).date().isoformat()
    result = []
    for university in json.loads(DATA.read_text(encoding="utf-8")):
        open_now = [a for a in university["admissions"]
                    if a["deadline"] and a["deadline"] >= today]
        if open_now:
            result.append({**university, "admissions": open_now})
    return result


def same(value, wanted):
    return not wanted or value.strip().lower() == wanted.strip().lower()


@app.get("/universities")
def universities(province: str = "", city: str = "", sector: str = "",
                 level: str = "", program: str = "", discipline: str = ""):
    result = []
    for university in load():
        if not (same(university["province"], province) and same(university["city"], city)
                and same(university["sector"], sector)):
            continue
        admissions = []
        for admission in university["admissions"]:
            if discipline and not any(same(g, discipline) for g in admission["groups"]):
                continue
            programs = [p for p in admission["programs"]
                        if same(p["level"], level) and program.lower() in p["name"].lower()]
            if programs or not (level or program):
                admissions.append({**admission, "programs": programs})
        if admissions:
            result.append({**university, "admissions": admissions})
    return result


@app.get("/universities/{slug}")
def university(slug: str):
    for item in load():
        if item["slug"] == slug:
            return item
    raise HTTPException(404, "University not found or no open admissions")

@app.get("/filters")
def filters():
    data = load()
    admissions = [a for u in data for a in u["admissions"]]
    programs = [p for a in admissions for p in a["programs"]]
    options = {
        "provinces": [u["province"] for u in data],
        "cities": [u["city"] for u in data],
        "sectors": [u["sector"] for u in data],
        "levels": [p["level"] for p in programs],
        "programs": [p["name"] for p in programs],
        "disciplines": [g for a in admissions for g in a["groups"]],
    }
    return {key: sorted(set(values) - {""}) for key, values in options.items()}