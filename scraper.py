"""Scrape pakadmissions.com into data/admissions.json.

Import-safe: importing this module does nothing. Run it with:
    python scraper.py [--pages 1]
or call scrape(max_pages=...) from another module (for example the RQ worker).
"""
import argparse
import json
import re
import time
from datetime import datetime
from html import unescape
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
from bs4 import BeautifulSoup

SITE = "https://www.pakadmissions.com"
LIST_URL = f"{SITE}/admissions"
PROVINCES = ["punjab", "sindh", "kpk", "balochistan", "ajk", "gb", "ict", "forces"]
DISCIPLINES = {
    "Arts and Humanities": "arts-and-humanities",
    "General": "general",
    "General / Other": "general-other",
}
OUTPUT = Path("data/admissions.json")

http = requests.Session()
http.headers["User-Agent"] = "pakadmissions-api student project"


def get_soup(url):
    for attempt in range(3):
        time.sleep(1 + attempt * 3)  # be polite; wait longer on retries
        try:
            response = http.get(url, timeout=30)
            response.raise_for_status()
            return BeautifulSoup(response.content, "html.parser")
        except requests.RequestException:
            if attempt == 2:
                raise


def details(soup):
    """Turn the label/value boxes on a page into a dictionary."""
    result = {}
    for item in soup.select(".detail-item-single"):
        label = item.select_one(".detail-label-single")
        value = item.select_one(".detail-value-single")
        if label and value:
            result[label.get_text(strip=True).rstrip(":")] = value.get_text(strip=True)
    return result


def clean(text):
    return " ".join(unescape(text).split())


def iso_date(text):
    found = re.search(r"\d{1,2}-[A-Za-z]{3}-\d{4}", text)
    return datetime.strptime(found.group(), "%d-%b-%Y").date().isoformat() if found else None


def slugify(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def guess_level(program):
    """Single-admission pages do not state the level, so read it from the name."""
    rules = [
        (r"PhD", "doctorate"),
        (r"MPhil", "mphil"),
        (r"(MS|MSc|MBA|MSN)\b", "master"),
        (r"ADP\b", "associate degree"),
        (r"(BS|BSc|BSN|BBA|BEd)\b", "bachelor"),
        (r"Diploma", "diploma"),
    ]
    for pattern, level in rules:
        if re.match(pattern, program, re.I):
            return level
    return "other"


def make_university(info, name, slug, admissions):
    website = info.get("Website", "")
    if website and not website.startswith("http"):
        website = "https://" + website
    return {
        "slug": slug,
        "name": name,
        "source_url": f"{SITE}/{slug}",
        "city": info.get("City", ""),
        "province": info.get("Province", "").lower(),
        "sector": info.get("Sector", "").lower(),
        "kind": info.get("University Type", ""),
        "website": website,
        "admissions": admissions,
    }


def parse_single(soup):
    """A page that shows one admission in a summary box."""
    info = details(soup)
    name = clean(info["University"])
    program = clean(info["Program"])
    admission = {
        "session": clean(info["Session"]),
        "deadline": iso_date(info.get("Last Date", "")),
        "source_url": soup.find("link", rel="canonical")["href"],
        "groups": [],
        "programs": [{"name": program, "level": guess_level(program)}],
    }
    return make_university(info, name, slugify(name), [admission])


def parse_university(soup):
    url = soup.find("link", rel="canonical")["href"]
    info = details(soup)
    name = clean(list(soup.select_one("div.detail-box").find_previous("div").stripped_strings)[-1])
    name = name.removesuffix(" Admission")
    admissions = []
    for block in soup.select(".session-block"):
        heading = block.select_one(".session-heading")
        date_tag = heading.select_one(".session-deadline")
        deadline = iso_date(date_tag.get_text()) if date_tag else None
        programs, source_url = [], url
        for item in block.select("li.program-item"):
            link = item.find("a")
            level = link.find_next_sibling("span")
            programs.append({
                "name": clean(link.get_text()),
                "level": level.get_text(strip=True).strip("()").lower() if level else "",
            })
            source_url = link["href"].split("?")[0]
        programs = list({(p["name"], p["level"]): p for p in programs}.values())
        admissions.append({
            "session": clean(heading.find(string=True)),
            "deadline": deadline,
            "source_url": source_url,
            "groups": [],
            "programs": programs,
        })
    return make_university(info, name, url.rstrip("/").split("/")[-1], admissions)


def find_website(university):
    """The official website is only shown on a program page."""
    for admission in university["admissions"]:
        page = get_soup(admission["source_url"])
        link = page.find("a", href=re.compile(r"\?adm_id=\d+"))
        website = details(page).get("Website")
        if not website and link:
            website = details(get_soup(link["href"])).get("Website")
        if website:
            return website
    return ""


def listing_rows(page_url, max_pages):
    """Return (link, name, session, deadline) for every row of a listing."""
    rows, empty = [], 0
    for number in range(1, max_pages + 1):
        new = []
        for tr in get_soup(f"{page_url}?page_num={number}").select("table tr"):
            link = tr.select_one("td a[href]")
            session = tr.select_one("td a[href] ~ span")
            date = tr.select_one(".deadline-date-btn")
            if link and session:
                row = (
                    link["href"],
                    clean(link.get_text()),
                    clean(session.get_text()),
                    iso_date(date.get_text()) if date else None,
                )
                if row not in rows and row not in new:
                    new.append(row)
        # pages can repeat rows, so stop only after two pages with nothing new
        empty = 0 if new else empty + 1
        if empty == 2:
            break
        rows += new
    print(f"{page_url.split('/')[-1]}: {len(rows)} rows")
    return rows


def extra_rows(path, max_pages):
    try:
        return listing_rows(f"{SITE}/admissions-in-{path}", max_pages)
    except requests.RequestException as error:
        print(f"Could not read {path}: {error}")
        return []


def merge(universities, found):
    """Add a university, or add its new sessions if we already have it."""
    saved = universities.setdefault(found["slug"], found)
    if saved is found:
        return
    for key in ("kind", "website"):
        saved[key] = saved[key] or found[key]
    sessions = {a["session"] for a in saved["admissions"]}
    saved["admissions"] += [a for a in found["admissions"] if a["session"] not in sessions]


def add_disciplines(universities, discipline_rows, total_rows):
    for discipline, rows in discipline_rows.items():
        if not rows or len(rows) >= total_rows:  # failed, or filter ignored
            print(f"Discipline not collected: {discipline}")
            continue
        keys = {(name.removesuffix(" Admission"), session) for _, name, session, _ in rows}
        matched = 0
        for university in universities.values():
            for admission in university["admissions"]:
                if (university["name"], admission["session"]) in keys:
                    admission["groups"].append(discipline)
                    matched += 1
        print(f"{discipline}: {matched} admissions")


def scrape(max_pages=100):
    """Build data/admissions.json. Raises RuntimeError on bad runs and keeps the old file."""
    universities, pages, failed = {}, {}, 0

    # The site's order changes between requests and a single list misses entries,
    # so combine the main list (read twice), province lists and discipline lists.
    rows = listing_rows(LIST_URL, max_pages) + listing_rows(LIST_URL, max_pages)
    for province in PROVINCES:
        rows += extra_rows(province, max_pages)
    discipline_rows = {name: extra_rows(path, max_pages) for name, path in DISCIPLINES.items()}
    for found in discipline_rows.values():
        rows += found
    rows = list(dict.fromkeys(rows))

    today = datetime.now(ZoneInfo("Asia/Karachi")).date().isoformat()
    # open only the pages that can still have an open admission
    links = list(dict.fromkeys(row[0] for row in rows if not row[3] or row[3] >= today))
    print(f"{len(rows)} rows listed, {len(links)} pages still open")

    for count, url in enumerate(links, 1):
        try:
            soup = get_soup(url)
            button = soup.select_one(".other-programs-btn")
            if button:  # a session page: open the university page instead
                url = button["href"]
                if url in pages:
                    continue
                soup = get_soup(url)
            pages[url] = True

            info = details(soup)
            if soup.select_one(".session-block"):
                university = parse_university(soup)
                if not university["website"]:
                    university["website"] = find_website(university)
            elif "Program" in info and "University" in info:
                university = parse_single(soup)
            elif "University Type" in info:  # university page, nothing open now
                print(f"No open admissions: {url}")
                continue
            else:
                print(f"Skipped (unknown layout): {url}")
                failed += 1
                continue

            merge(universities, university)
            print(f"{count}/{len(links)} {university['name']}")
        except Exception as error:  # one bad page must not stop the run
            print(f"Failed: {url}: {error}")
            failed += 1

    if not universities or failed > len(links) * 0.1:
        raise RuntimeError(f"{failed} pages failed. Old data was kept.")

    add_disciplines(universities, discipline_rows, len(rows))

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    temp = OUTPUT.with_suffix(".tmp")
    temp.write_text(
        json.dumps(list(universities.values()), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    temp.replace(OUTPUT)
    print(f"Saved {len(universities)} universities, {failed} failed")
    return len(universities), failed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Refresh data/admissions.json")
    parser.add_argument("--pages", type=int, default=100)
    args = parser.parse_args()
    scrape(max_pages=args.pages)