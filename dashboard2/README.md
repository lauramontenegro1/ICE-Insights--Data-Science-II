# TaskBridge IT — Dashboard 2 · Learning Path

Streamlit dashboard for the learning part of Dashboard 2. Same structure,
theme and safety rules as Dashboard 1 (`feature/dashboard1`), so both can
later be combined into one app.

Five sections:

1. **Required New Skills**: skills of the target occupation the employee
   does not have yet, with priority.
2. **Personalised Learning Path**: those skills in three ordered stages.
3. **Recommended Courses**: from the bundled Coursera catalogue
   (6,645 courses), matched to the skills in the path.
4. **Learning Progress**: mark skills as Not started / In progress /
   Completed; download and re-upload the plan.
5. **Optional Job Vacancies**: Jooble search (with API key) or search links.

## Run it (Windows PowerShell, inside this folder)

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env        # then edit .env, see below
.\.venv\Scripts\python.exe -m streamlit run app.py
```

The browser opens at http://localhost:8501. Stop with Ctrl+C.
Run the tests with `.\.venv\Scripts\python.exe -m pytest -q`.

In `.env`, set `DATABASE_URL` to the **relational tables** branch
(Neon → Connect → pooling off). Prefer a read-only role. Never upload `.env`.

## Data it reads (read-only)

| Table | Used for | Required? |
|---|---|---|
| `occupations` | Current and target occupation pickers | yes |
| `occupations_skills` | Skills of each occupation, essential/optional | yes |
| `skills` | Skill names, descriptions, type | yes |
| `skill_labels` | Alternative skill names, for course matching | only with a course catalogue |
| `task_skills` + `occupations_task` + `tasks` | "Used in tasks such as…" examples | optional |

The column names of `occupations_skills` are detected automatically
(`occupation_id`, `skill_id`, and `relation_type` or a similar name). If
they differ, the page shows the columns it found.

## How the calculations work (`dashboard2/analytics.py`)

**Ratings (0–4)**: the employee's level per skill:
0 no knowledge · 1 some · 2 basic tasks with guidance · 3 works
independently · 4 complex tasks, supports others.
Until the profile form provides real ratings, the page pre-fills 3 for
skills the current occupation also needs and 0 for the rest; the employee
corrects them in "Rate your skills for this role".

**Status**: 0–1 New skill · 2 Develop further · 3 Mostly covered ·
4 Already strong. Skills rated 0–2 go into the learning path.

**Priority**

```
priority = (3 × essential + 1 × optional + 2 × demand) × (4 − rating) / 4
```

- essential / optional: 1 or 0 from ESCO
- demand: share of job ads mentioning the skill, **0 until job-ad data is connected**
- (4 − rating) / 4: size of the gap (1 = no knowledge, 0 = already strong)

The first part is the team's Engine 6 formula; the gap factor is a proposed
addition so that a skill the employee already knows well is not trained again.

**Learning path stages**
1. Essential foundations: essential *knowledge* (understand concepts first)
2. Essential practice: essential *skills/competences* (then apply them)
3. Optional extensions: optional skills

Within each stage: highest priority first.

**Essential skills covered**: share of the target role's essential
skills rated 3 or 4.

## Focused path (shorter lists)

Essential skills are always shown. An optional skill is shown only if at
least one task of the target occupation uses it (task_skills). The other
optional skills are not deleted: they are listed in a collapsed box under
section 1, and the switch "Include all optional skills" adds them back to
the path, courses and progress. If the target has no task links, nothing
is hidden. Each learning-path stage is a collapsible box (first one open).

Effect (default ratings): web developer -> software developer 30 -> 21 skills;
software developer -> data scientist 95 -> 77; data analyst -> data engineer
stays 15 (no task links, so nothing hidden).

## Courses (`dashboard2/courses.py`, `data/coursera_courses.csv`)

**Data:** `data/coursera_courses.csv`, 6,645 Coursera courses (title,
provider, URL, skills, level, hours), made from the Hugging Face dataset
[azrai99/coursera-course-dataset](https://huggingface.co/datasets/azrai99/coursera-course-dataset)
(Coursera scrape from 2024, licence Apache-2.0). It is a snapshot: courses
may have changed or been removed since. To use another catalogue, set
`COURSE_CATALOGUE_CSV` in `.env` (columns `title, provider, url, skills`,
optional `duration_hours, level, price, esco_skill_ids`).

**How it was prepared (`tools/`, run once):**
1. `make_coursera_catalogue.py`: converts the raw file: skills list → text,
   "Beginner level" → "Beginner", schedule text → total hours
   ("10 hours to complete" → 10; "2 months (at 10 hours a week)" → 87).
2. `map_course_skills.py`: maps each Coursera skill tag to the closest
   TaskBridge ESCO skill with the embedding model all-MiniLM-L6-v2 (same
   as the task–skill links), if similarity ≥ 0.80. Threshold chosen by
   inspecting samples (≥ 0.80 mostly correct; 0.75–0.80 mixed). Result:
   1,886 of 9,135 tags mapped; 3,515 courses have at least one ESCO skill.
   Stored in the column `esco_skill_ids`, so the dashboard needs no model.

**Matching:** a course teaches a path skill if (a) one of its tags was
mapped to that skill, or (b) one of the skill's names (preferred or
alternative, at least 4 characters) appears as a whole phrase in the course
title or skills.

**Selection:** greedy: each time the course covering the most still-missing
skills (ties: higher priority, then fewer hours), until nothing more can be
covered. Shows total hours and weeks at a chosen weekly effort. Skills
without any course get Coursera/edX search links.

**Measured coverage** (skills in the path that get at least one course):
web developer → software developer 16 of 30; data analyst → data engineer
10 of 15; software developer → data scientist 54 of 95. Name matching alone
gave 6, 6 and 28.

## Progress

Kept while the page is open (Streamlit session). "Download my plan" saves a
CSV; uploading it later restores the statuses. Saving progress in the
database would need employee login and write access, which is out of scope
for this read-only prototype.

## Job vacancies (`dashboard2/jobs.py`)

With `JOOBLE_API_KEY` in `.env`, the button searches Jooble for the target
occupation (same API as `feature/job-search`). Without a key: LinkedIn and
Indeed search links. Nothing is searched until the employee clicks.

## Integration with the team app

```python
from dashboard2.page import render_dashboard2
render_dashboard2(occupation_id=profile["current_occupation_id"],
                  target_occupation_id=chosen_target_id,
                  ratings=profile["skill_ratings"])   # {skill_id: 0-4}
```

Without arguments the page shows its own pickers. It also reads
`st.session_state["selected_target_occupation_id"]` as the default target,
so Dashboard 1 / Recommendations can hand over a chosen occupation (key to
be agreed with the team).

## Code map

- `app.py`: entry point
- `dashboard2/data.py`: read-only SQL, table/column detection
- `dashboard2/analytics.py`: ratings, priority, path, readiness, progress
- `dashboard2/courses.py`: catalogue loading, matching, selection, search links
- `data/coursera_courses.csv`: course catalogue with ESCO skill IDs
- `tools/`: scripts that built the catalogue (need the raw file / sentence-transformers)
- `dashboard2/jobs.py`: Jooble and search links
- `dashboard2/page.py`: the five sections
- `dashboard2/styles.py`: colours (same palette as Dashboard 1)
- `tests/test_learning_path.py`: 11 tests for the calculations

## Limitations

- Ratings are self-assessed (later from the profile form), not verified.
- `demand` is 0 until job-ad data is connected, so priorities currently
  only separate essential (3.0) from optional (1.0) and by rating.
- Stage order (knowledge before skills) is a simple rule, not a full
  prerequisite model; ESCO's broader/narrower relations could refine it.
- Course matches are not reviewed: some are debatable (e.g. "Introduction to
  CATIA V5" for "engineering principles"), and some skills have no course.
- The Coursera data is a 2024 snapshot, English courses only.
- Occupations without O*NET tasks (e.g. data engineer) show no task examples.
