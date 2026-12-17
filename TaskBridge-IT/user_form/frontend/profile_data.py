"""
Data for the employee profile form, and its connection to the backend.

Occupations, skills and tasks come from the cleaned ESCO / O*NET tables in
cleaning_data/, exported to frontend/data/ by `python export_frontend_data.py`.
Submitted profiles are sent to the profile API in backend/ (POST /api/profiles), which
assigns the profile ID and submission time and stores them. Set PROFILE_API_URL
(default http://127.0.0.1:8000) and, if the backend uses one, PROFILE_API_KEY.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Dict, List, Tuple

import requests
import streamlit as st

HERE = Path(__file__).resolve().parent
DATA_DIR = HERE / "data"

LANGUAGES = ["German", "English", "French", "Spanish", "Hindi"]
LANGUAGE_LEVELS = ["A1", "A2", "B1", "B2", "C1", "C2", "Native / bilingual"]
SENIORITY_LEVELS = ["Entry level", "Mid-level", "Senior", "Lead", "Manager", "Director"]
QUALIFICATIONS = [
    "Secondary education",
    "Professional qualification",
    "Bachelor's degree",
    "Master's degree",
    "Doctorate",
]
AI_SKILLS = [
    "AI literacy",
    "Prompting AI tools",
    "Evaluating AI outputs",
    "Responsible AI use",
    "AI workflow design",
    "Working with AI-powered tools",
]
# Used for "Current role" ratings when the occupation has no ESCO skills (e.g. "Other").
FALLBACK_ROLE_SKILLS = ["Software development", "API integration", "Technical problem solving"]
TARGET_ROLE_SKILLS = ["Machine learning fundamentals"]
AI_ROLES = [
    {
        "id": "ai-quality-assurance-engineer",
        "title": "AI Quality Assurance Engineer",
        "description": "Checks AI-generated tests and testing tools",
    },
    {
        "id": "ai-test-automation-specialist",
        "title": "AI Test Automation Specialist",
        "description": "Builds AI-assisted testing into pipelines",
    },
    {
        "id": "ai-data-quality-specialist",
        "title": "AI Data Quality Specialist",
        "description": "Validates AI-generated data and data processes",
    },
    {
        "id": "llmops-ai-platform-engineer",
        "title": "LLMOps / AI Platform Engineer",
        "description": "Deploys and monitors AI models and tools",
    },
    {
        "id": "ai-solutions-integration-engineer",
        "title": "AI Solutions / Integration Engineer",
        "description": "Connects AI services to business systems",
    },
    {
        "id": "ai-product-owner",
        "title": "AI Product Owner",
        "description": "Shapes AI-supported products and features",
    },
    {
        "id": "ai-governance-compliance-specialist",
        "title": "AI Governance & Compliance Specialist",
        "description": "Responsible use, policies, EU AI Act",
    },
    {
        "id": "ai-workflow-automation-designer",
        "title": "AI Workflow / Automation Designer",
        "description": "Redesigns processes around AI agents",
    },
]
GENERAL_INTERESTS = [
    "Data and analytics",
    "Automation",
    "Cloud and infrastructure",
    "Security",
    "Software architecture",
    "User experience and design",
    "Product and business strategy",
    "Teaching and mentoring",
    "Leading people",
    "Research and innovation",
]

EMPTY_DETAILS = {"essentialSkills": [], "optionalSkills": [], "tasks": []}


def _read_json(name: str):
    with open(DATA_DIR / name, encoding="utf-8") as f:
        return json.load(f)


def _conn():
    return st.connection("neon", type="sql")


# cache_resource hands out the same objects on every run: treat them as read-only.
@st.cache_resource(ttl=3600)
def load_options() -> dict:
    """Occupations and the ESCO skill list, read from Neon, plus lookups built from them."""
    conn = _conn()
    occ = conn.query(
        "SELECT id, title FROM occupations WHERE title IS NOT NULL ORDER BY title",
        ttl=3600,
    )
    # The database has no career area / sector: the form shows one searchable list instead.
    occupations = [{"id": r.id, "title": r.title, "sector": "", "area": ""} for r in occ.itertuples()]
    sk = conn.query("SELECT preferred_label FROM skills ORDER BY preferred_label", ttl=3600)
    skills = list(dict.fromkeys(sk["preferred_label"]))
    all_occupations = list(dict.fromkeys(o["title"] for o in occupations)) + ["Not sure"]
    return {
        "careerAreas": [],
        "occupations": occupations,
        "occupationsById": {o["id"]: o for o in occupations},
        "allOccupations": all_occupations,
        "occupationByLower": {title.lower(): title for title in all_occupations},
        "skills": skills,
        "skillByLower": {skill.lower(): skill for skill in skills},
    }


@st.cache_data(ttl=3600, show_spinner=False)
def _details_from_db(occupation_id: str) -> dict:
    conn = _conn()
    rel = conn.query(
        "SELECT preferred_label, relation_type FROM occupations_skills "
        "WHERE occupation_id = :o AND preferred_label IS NOT NULL ORDER BY preferred_label",
        params={"o": occupation_id},
        ttl=3600,
    )
    tasks = conn.query(
        "SELECT DISTINCT t.id, t.task_description FROM tasks t JOIN occupations o "
        "ON (t.occupation_onet_id = o.onet_id OR t.occupation_id_esco = o.esco_id) "
        "WHERE o.id = :o ORDER BY t.task_description",
        params={"o": occupation_id},
        ttl=3600,
    )
    return {
        "essentialSkills": [r.preferred_label for r in rel.itertuples() if r.relation_type == "essential"],
        "optionalSkills": [r.preferred_label for r in rel.itertuples() if r.relation_type == "optional"],
        "tasks": [{"id": r.id, "text": r.task_description} for r in tasks.itertuples()],
    }


def occupation_details(occupation_id: str) -> dict:
    """Essential/optional ESCO skills and O*NET tasks for one occupation."""
    if not occupation_id or occupation_id == "other":
        return EMPTY_DETAILS
    return _details_from_db(occupation_id)


def rating_skill_rows(details: dict, own_skills: List[str]) -> List[Tuple[str, str]]:
    """
    Every skill the ratings step asks about besides the employee's own, as (skill, tag).
    "Current role" uses the first 3 essential ESCO skills of the chosen occupation.
    """
    seen = {skill.lower() for skill in own_skills}
    rows: List[Tuple[str, str]] = []

    def push(skills: List[str], tag: str, limit: float = float("inf")) -> None:
        added = 0
        for skill in skills:
            if added >= limit:
                break
            if skill.lower() in seen:
                continue
            seen.add(skill.lower())
            rows.append((skill, tag))
            added += 1

    role_skills = details["essentialSkills"] or FALLBACK_ROLE_SKILLS
    push(AI_SKILLS, "AI skill")
    push(role_skills, "Current role", 3)
    push(TARGET_ROLE_SKILLS, "Target role")
    return rows


API_URL = os.environ.get("PROFILE_API_URL", "http://127.0.0.1:8000").rstrip("/")
API_KEY = os.environ.get("PROFILE_API_KEY", "")
TIMEOUT_SECONDS = 15


def _headers() -> Dict[str, str]:
    return {"X-API-Key": API_KEY} if API_KEY else {}


def _error_detail(response: requests.Response) -> str:
    try:
        detail = response.json().get("detail", response.text)
    except ValueError:
        return response.text[:300] or response.reason
    if isinstance(detail, list):  # validation errors: [{"loc": [...], "msg": "..."}]
        return "; ".join(
            f"{'.'.join(str(part) for part in error.get('loc', [])[1:])}: {error.get('msg', '')}" for error in detail[:5]
        )
    return str(detail)


def save_profile(profile: dict) -> Dict[str, str]:
    """Grava o perfil no Neon (profile_db.py). Devolve {profileId, submittedAt, ..., userSkills, ...}."""
    import profile_db

    return profile_db.save_profile(profile)


@st.cache_data(ttl=10, show_spinner=False)
def backend_problem() -> str:
    """Vazio se o Neon responde; senão, o que está errado."""
    try:
        st.connection("neon", type="sql").query("SELECT 1", ttl=0)
    except Exception as error:
        return f"The database is not reachable, so the profile cannot be submitted yet ({type(error).__name__})."
    return ""