"""Optional job vacancies for the target occupation.

Uses Shihang's Jooble integration (feature/job-search) when JOOBLE_API_KEY
is set in .env; otherwise shows search links. The API is only called when
the employee clicks the button, never automatically.
"""
import os
from urllib.parse import quote_plus

JOOBLE_URL = "https://de.jooble.org/api/"


def jooble_available():
    return bool(os.environ.get("JOOBLE_API_KEY"))


def search_jooble(keywords, location="Germany", limit=10):
    import requests

    key = os.environ.get("JOOBLE_API_KEY")
    if not key:
        raise ValueError("JOOBLE_API_KEY is missing.")
    response = requests.post(JOOBLE_URL + key, timeout=15, json={
        "keywords": keywords, "location": location,
        "page": 1, "ResultOnPage": limit,
    })
    if response.status_code != 200:
        raise RuntimeError(f"Jooble API error: {response.status_code}")
    data = response.json()
    jobs = [{
        "title": j.get("title", ""),
        "company": j.get("company", ""),
        "location": j.get("location", ""),
        "description": j.get("snippet", ""), "type": j.get("type", ""),
        "salary": j.get("salary", ""),
        "link": j.get("link", ""),
    } for j in data.get("jobs", [])[:limit]]
    return {"total_count": data.get("totalCount"), "jobs": jobs}


def search_links(title, location="Germany"):
    t, loc = quote_plus(title), quote_plus(location)
    return {
        "LinkedIn": f"https://www.linkedin.com/jobs/search/?keywords={t}&location={loc}",
        "Indeed": f"https://de.indeed.com/jobs?q={t}&l={loc}",
    }

