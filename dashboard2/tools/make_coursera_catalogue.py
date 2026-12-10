"""
Convert the Coursera course dataset into the dashboard's course catalogue.

Source:  azrai99/coursera-course-dataset on Hugging Face
         (file coursera_course_2024.csv, licence Apache-2.0, scraped 2024)
         https://huggingface.co/datasets/azrai99/coursera-course-dataset
Output:  data/coursera_courses.csv with the columns the dashboard expects:
         title, provider, url, skills, duration_hours, level

Usage:   python tools/make_coursera_catalogue.py <coursera_course_2024.csv>
"""
import ast
import re
import sys
from pathlib import Path

import pandas as pd

src = Path(sys.argv[1])
out = Path(__file__).resolve().parent.parent / "data" / "coursera_courses.csv"
out.parent.mkdir(exist_ok=True)

raw = pd.read_csv(src)


def skills(cell):
    """"['SQL', 'Python', 'SQL']" -> "SQL; Python" (literal list only, no code run)."""
    if not isinstance(cell, str) or not cell.startswith("["):
        return ""
    try:
        values = ast.literal_eval(cell)
    except (ValueError, SyntaxError):
        return ""
    unique = dict.fromkeys(str(v).strip() for v in values if str(v).strip())
    return "; ".join(unique)


def hours(cell):
    """Turn Coursera's schedule text into total hours (None if unknown).

    "10 hours to complete (3 weeks at 3 hours a week)" -> 10
    "2 months (at 10 hours a week)"                    -> 2 x 4.33 x 10 = 87
    "3 weeks at 5 hours a week"                        -> 15
    """
    if not isinstance(cell, str):
        return None
    text = cell.lower()
    m = re.search(r"(\d+(?:\.\d+)?)\s*hours?\s+to complete", text)
    if m:
        return float(m.group(1))
    weekly = re.search(r"(\d+(?:\.\d+)?)\s*hours?\s+a week", text)
    months = re.search(r"(\d+(?:\.\d+)?)\s*months?", text)
    weeks = re.search(r"(\d+(?:\.\d+)?)\s*weeks?", text)
    if weekly and months:
        return round(float(months.group(1)) * 4.33 * float(weekly.group(1)))
    if weekly and weeks:
        return float(weeks.group(1)) * float(weekly.group(1))
    return None


catalogue = pd.DataFrame({
    "title": raw["title"].astype(str).str.strip(),
    "provider": "Coursera · " + raw["Organization"].fillna("").astype(str).str.strip(),
    "url": raw["URL"].astype(str).str.strip(),
    "skills": raw["Skills"].map(skills),
    "duration_hours": raw["Schedule"].map(hours),
    "level": raw["Level"].fillna("").str.replace(" level", "", regex=False),
})
catalogue = catalogue[catalogue["url"].str.startswith("https://www.coursera.org/")]
catalogue = catalogue.drop_duplicates("url").reset_index(drop=True)
catalogue.to_csv(out, index=False)

print(f"{len(catalogue)} courses -> {out}")
print("with skills:", (catalogue["skills"] != "").sum(),
      "| with hours:", catalogue["duration_hours"].notna().sum(),
      "| with level:", (catalogue["level"] != "").sum())
