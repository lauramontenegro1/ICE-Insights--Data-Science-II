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


# cache_resource hands out the same objects on every run: treat them as read-only.
@st.cache_resource
def load_options() -> dict:
    """Career areas, occupations and the ESCO skill list, plus lookups built from them."""
    data = _read_json("options.json")
    occupations = data["occupations"]
    all_occupations = [o["title"] for o in occupations] + ["Not sure"]
    return {
        "careerAreas": data["careerAreas"],
        "occupations": occupations,
        "occupationsById": {o["id"]: o for o in occupations},
        "allOccupations": all_occupations,
        "occupationByLower": {title.lower(): title for title in all_occupations},
        "skills": data["skills"],
        "skillByLower": {skill.lower(): skill for skill in data["skills"]},
    }


@st.cache_resource
def _load_occupation_details() -> Dict[str, dict]:
    return _read_json("occupation_details.json")


def occupation_details(occupation_id: str) -> dict:
    """Essential/optional ESCO skills and O*NET tasks for one occupation."""
    if not occupation_id or occupation_id == "other":
        return EMPTY_DETAILS
    return _load_occupation_details().get(occupation_id, EMPTY_DETAILS)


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
    """
    Send the profile to the backend (POST /api/profiles). The backend assigns the
    profile ID and the submission time and returns them as
    {profileId, submittedAt, submittedDate, submittedTime, timeZone, file}.
    """
    try:
        response = requests.post(f"{API_URL}/api/profiles", json=profile, headers=_headers(), timeout=TIMEOUT_SECONDS)
    except requests.RequestException as error:
        raise ConnectionError(f"the profile backend at {API_URL} could not be reached ({type(error).__name__}).") from error
    if response.status_code != 201:
        raise ValueError(f"the backend refused it (HTTP {response.status_code}): {_error_detail(response)}")
    return response.json()


@st.cache_data(ttl=10, show_spinner=False)
def backend_problem() -> str:
    """Empty if the backend answers GET /api/health, otherwise what is wrong."""
    try:
        response = requests.get(f"{API_URL}/api/health", timeout=3)
    except requests.RequestException:
        return f"The profile backend at {API_URL} is not reachable, so the profile cannot be submitted yet."
    if response.status_code != 200:
        return f"The profile backend at {API_URL} answered HTTP {response.status_code}."
    return ""
