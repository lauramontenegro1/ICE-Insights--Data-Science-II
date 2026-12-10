"""
Export the cleaned occupation, skill and task tables to JSON for the frontend form.

Reads   cleaning_data/{occupations,sectors,skills,occupation_skills,tasks}.csv
Writes  frontend/src/data/options.json             (small: loaded with the page)
        frontend/src/data/occupation_details.json  (large: loaded when an occupation is picked)

Run from the repository root:  python export_frontend_data.py
"""

import csv
import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "cleaning_data"
OUT = ROOT / "frontend" / "src" / "data"

# Career areas shown in the form, keyed by ISCO-08 unit group (first 4 digits of occupation_id).
CAREER_AREAS = {
    "IT": ["2511", "2512", "2513", "2514", "2519", "3511", "3512", "3513", "3514"],
    "Engineering": ["2151", "2152", "2153", "3113", "3114", "3521", "3522"],
    "Management": ["1211", "1213", "1330"],
    "Business": [
        "2411", "2412", "2413", "2421", "2422", "2423", "2424",
        "2431", "2432", "2433", "2434",
        "3311", "3312", "3313", "3314", "3315",
        "3321", "3322", "3323", "3324", "3331", "3341",
    ],
}
AREA_BY_ISCO = {isco: area for area, groups in CAREER_AREAS.items() for isco in groups}


def read(name):
    with open(SRC / name, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def display_title(title):
    """'software developer' -> 'Software developer'; leaves 'eBusiness manager', 'ICT ...' alone."""
    if len(title) > 1 and title[0].islower() and title[1].islower():
        return title[0].upper() + title[1:]
    return title


def main():
    sectors = {row["sector_id"]: row["sector_name"] for row in read("sectors.csv")}

    occupations = []
    for row in read("occupations.csv"):
        isco = row["occupation_id"].split(".")[0]
        if isco not in AREA_BY_ISCO:
            raise SystemExit(f"No career area for ISCO group {isco} ({row['canonical_title']})")
        occupations.append(
            {
                "id": row["occupation_id"],
                "title": display_title(row["canonical_title"]),
                "area": AREA_BY_ISCO[isco],
                "sector": sectors.get(isco, isco),
            }
        )
    occupations.sort(key=lambda o: (o["area"], o["sector"], o["title"].lower()))
    known_ids = {o["id"] for o in occupations}

    skills = sorted((row["skill_label"] for row in read("skills.csv")), key=str.lower)

    details = {oid: {"essentialSkills": [], "optionalSkills": [], "tasks": []} for oid in known_ids}
    for row in read("occupation_skills.csv"):
        key = "essentialSkills" if row["occupation_skill_relation_type"] == "essential" else "optionalSkills"
        details[row["occupation_id"]][key].append(row["skill_label"])

    seen_tasks = defaultdict(set)
    for row in read("tasks.csv"):
        oid, text = row["occupation_id"], row["task_description"].strip()
        if oid not in details or text.lower() in seen_tasks[oid]:
            continue  # unknown occupation or duplicate statement for the same occupation
        seen_tasks[oid].add(text.lower())
        details[oid]["tasks"].append({"id": row["task_id"], "text": text})

    for d in details.values():
        d["essentialSkills"].sort(key=str.lower)
        d["optionalSkills"].sort(key=str.lower)

    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "options.json", "w", encoding="utf-8") as f:
        json.dump(
            {"careerAreas": list(CAREER_AREAS), "occupations": occupations, "skills": skills},
            f,
            ensure_ascii=False,
            separators=(",", ":"),
        )
    with open(OUT / "occupation_details.json", "w", encoding="utf-8") as f:
        json.dump(details, f, ensure_ascii=False, separators=(",", ":"))

    n_tasks = sum(len(d["tasks"]) for d in details.values())
    print(f"{len(occupations)} occupations, {len(skills)} skills, {n_tasks} tasks -> {OUT}")


if __name__ == "__main__":
    main()
