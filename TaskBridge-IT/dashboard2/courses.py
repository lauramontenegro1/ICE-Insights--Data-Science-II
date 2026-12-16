"""Course recommendations.

Courses come from the bundled Coursera catalogue (data/coursera_courses.csv,
built by tools/make_coursera_catalogue.py and tools/map_course_skills.py).
Another catalogue can be used by setting COURSE_CATALOGUE_CSV in .env.
Skills without any matching course get search links. No course is invented.

Required CSV columns: title, provider, url, skills
Optional columns:     duration_hours, level, price, esco_skill_ids
"""
import os
import re
from pathlib import Path
from urllib.parse import quote_plus

import pandas as pd

REQUIRED = ["title", "provider", "url", "skills"]
MIN_LABEL_LENGTH = 4   # very short names such as "C" or "R" match too much text


BUNDLED = Path(__file__).resolve().parent.parent / "data" / "coursera_courses.csv"
SOURCE_NOTE = ("Courses: Coursera catalogue snapshot from 2024 "
               "([azrai99/coursera-course-dataset]"
               "(https://huggingface.co/datasets/azrai99/coursera-course-dataset), "
               "Apache-2.0). Availability, content and prices may have changed; "
               "check the course page.")


def catalogue_path():
    """COURSE_CATALOGUE_CSV from .env if set, otherwise the bundled Coursera file."""
    setting = os.environ.get("COURSE_CATALOGUE_CSV")
    return Path(setting) if setting else BUNDLED


def load_catalogue(path):
    df = pd.read_csv(path, dtype=str)
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        raise ValueError(f"Course catalogue is missing columns: {missing}")
    if "duration_hours" in df.columns:
        df["duration_hours"] = pd.to_numeric(df["duration_hours"], errors="coerce")
    return df.fillna({"skills": "", "title": "", "esco_skill_ids": "", "level": ""})


def match_courses(catalogue, path, labels):
    """Which path skills does each course teach?

    A course teaches a skill when (a) one of its tags was mapped to that
    skill beforehand (column esco_skill_ids), or (b) one of the skill's names
    (preferred or alternative, from skill_labels, at least 4 characters)
    appears as a whole phrase in the course's title or skills text.
    """
    names = {}
    for skill_id, label in zip(labels["skill_id"], labels["label"]):
        label = str(label).strip().lower()
        if len(label) >= MIN_LABEL_LENGTH:
            names.setdefault(skill_id, set()).add(label)
    for skill_id, skill in zip(path["skill_id"], path["skill"]):
        if len(skill) >= MIN_LABEL_LENGTH:
            names.setdefault(skill_id, set()).add(skill.lower())

    patterns = {s: re.compile("|".join(r"\b" + re.escape(n) + r"\b" for n in sorted(ns)))
                for s, ns in names.items()}
    has_mapping = "esco_skill_ids" in catalogue.columns
    rows = []
    for _, course in catalogue.iterrows():
        text = f"{course['title']} {course['skills']}".lower()
        # precomputed tag -> ESCO mapping (tools/map_course_skills.py), if present
        mapped = set(str(course["esco_skill_ids"]).split(";")) if has_mapping else set()
        covered = [s for s in path["skill_id"]
                   if s in mapped or (s in patterns and patterns[s].search(text))]
        if covered:
            rows.append({**course.to_dict(), "covers": covered})
    return pd.DataFrame(rows)


def select_courses(matches, path):
    """Pick a small set of courses that covers as many path skills as possible.

    Greedy: repeatedly take the course that covers the most still-missing
    skills (ties: higher-priority skills first, then shorter course).
    """
    if matches.empty:
        return matches
    priority = dict(zip(path["skill_id"], path["priority"]))
    remaining = set(path["skill_id"])
    chosen, pool = [], matches.copy()
    while remaining and not pool.empty:
        def score(row):
            new = [s for s in row["covers"] if s in remaining]
            hours = row.get("duration_hours")
            hours = hours if pd.notna(hours) else float("inf")
            return (len(new), sum(priority.get(s, 0) for s in new), -hours)
        scores = pool.apply(score, axis=1)
        best = scores.idxmax()
        if scores[best][0] == 0:
            break
        course = pool.loc[best]
        chosen.append(course)
        remaining -= set(course["covers"])
        pool = pool.drop(index=best)
    return pd.DataFrame(chosen).reset_index(drop=True)


def search_links(skill):
    q = quote_plus(skill)
    return {
        "Coursera": f"https://www.coursera.org/search?query={q}",
        "edX": f"https://www.edx.org/search?q={q}",
    }

