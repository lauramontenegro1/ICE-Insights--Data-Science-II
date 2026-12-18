

from __future__ import annotations

from typing import Dict, List, Tuple

import streamlit as st

from . import db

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


# cache_resource hands out the same objects on every run: treat them as read-only.
@st.cache_resource(ttl=3600)
def load_options() -> dict:
    """Occupations and the ESCO skill list, read from Neon, plus lookups built from them."""
    occ = db.read("SELECT id, title FROM occupations WHERE title IS NOT NULL ORDER BY title")
    # The database has no career area / sector: the form shows one searchable list instead.
    occupations = [{"id": r["id"], "title": r["title"], "sector": "", "area": ""} for r in occ]
    sk = db.read("SELECT preferred_label FROM skills ORDER BY preferred_label")
    skills = list(dict.fromkeys(r["preferred_label"] for r in sk))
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
    rel = db.read(
        "SELECT preferred_label, relation_type FROM occupations_skills "
        "WHERE occupation_id = %(o)s AND preferred_label IS NOT NULL ORDER BY preferred_label",
        {"o": occupation_id},
    )
    tasks = db.read(
        "SELECT DISTINCT t.id, t.task_description FROM tasks t JOIN occupations o "
        "ON (t.occupation_onet_id = o.onet_id OR t.occupation_id_esco = o.esco_id) "
        "WHERE o.id = %(o)s ORDER BY t.task_description",
        {"o": occupation_id},
    )
    return {
        "essentialSkills": [r["preferred_label"] for r in rel if r["relation_type"] == "essential"],
        "optionalSkills": [r["preferred_label"] for r in rel if r["relation_type"] == "optional"],
        "tasks": [{"id": r["id"], "text": r["task_description"]} for r in tasks],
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


def save_profile(profile: dict) -> Dict[str, str]:
    """Grava o perfil no Neon (db.py). Devolve {profileId, submittedAt, ..., userSkills, ...}."""
    return db.save_profile(profile)


def backend_problem() -> str:
    """Vazio se dá para gravar no Neon; senão, o que está errado."""
    return db.write_problem()