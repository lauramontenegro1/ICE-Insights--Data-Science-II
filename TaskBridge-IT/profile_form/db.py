

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from typing import Dict, List, Optional

import psycopg
import streamlit as st
from psycopg.rows import dict_row

MIN_RATING_AS_HAS = 1  # rating 0 = "não tenho a skill"; 1 a 4 conta como tem


def read_url() -> Optional[str]:
    return os.environ.get("DATABASE_URL") or os.environ.get("PROFILE_DATABASE_URL")


def write_url() -> Optional[str]:
    return os.environ.get("PROFILE_DATABASE_URL")


def read(sql: str, params: Optional[dict] = None) -> List[dict]:
    url = read_url()
    if not url:
        raise ConnectionError("No database configured: set DATABASE_URL in the .env file.")
    with psycopg.connect(url, connect_timeout=10, row_factory=dict_row) as conn:
        return conn.execute(sql, params).fetchall()


def _norm(value: str) -> str:
    return " ".join(str(value).lower().split())


@st.cache_data(ttl=3600, show_spinner=False)
def _skill_ids() -> Dict[str, object]:
    rows = read("SELECT id AS skill_id, preferred_label FROM skills")
    return {_norm(r["preferred_label"]): r["skill_id"] for r in rows}


@st.cache_data(ttl=3600, show_spinner=False)
def _occupation_ids() -> Dict[str, object]:
    rows = read("SELECT id AS occupation_id, title FROM occupations WHERE title IS NOT NULL")
    return {_norm(r["title"]): r["occupation_id"] for r in rows}


def build_rows(profile: dict, skill_ids: Dict[str, object], occ_ids: Dict[str, object]) -> dict:
    """Parte pura (sem banco): transforma o perfil nas linhas das tabelas e nas chaves da sessão."""
    strengths = set(profile.get("topSkills", []))
    origin = {s["label"]: s.get("origin", "") for s in profile.get("skills", [])}
    ratings: Dict[str, int] = profile.get("ratings", {})

    labels = list(dict.fromkeys([s["label"] for s in profile.get("skills", [])] + list(ratings)))
    skill_rows = []
    for name in labels:
        rating = ratings.get(name)
        skill_rows.append(
            {
                "label": name,
                "skill_id": skill_ids.get(_norm(name)),
                "rating": None if rating is None else int(rating),
                "is_strength": name in strengths,
                "origin": origin.get(name, "role/ai"),
            }
        )

    target_rows = [
        {"label": t["label"], "occupation_id": occ_ids.get(_norm(t["label"]))}
        for t in profile.get("targetOccupations", [])
        if t["label"] != "Not sure"
    ]

    # O formulário já guarda occupations.id em occupationId; o título é só reserva.
    title = profile.get("occupation", "")
    chosen = profile.get("occupationId", "")
    if chosen and chosen != "other":
        current_id = chosen
    else:
        current_id = occ_ids.get(_norm(title)) if title and title != "Other" else None

    # O que o job matching lê da sessão: só skills com rating 1-4 e que existem em `skills`.
    has = [r for r in skill_rows if r["skill_id"] is not None and (r["rating"] or 0) >= MIN_RATING_AS_HAS]
    return {
        "skills": skill_rows,
        "targets": target_rows,
        "current_occupation_id": current_id,
        "user_skills": [r["skill_id"] for r in has],
        "user_skill_ratings": {r["skill_id"]: r["rating"] for r in has},
        # Every rating given to a skill that exists in `skills`, 0 included (Dashboard 2 pre-fills with it).
        "all_ratings": {r["skill_id"]: r["rating"] for r in skill_rows
                        if r["skill_id"] is not None and r["rating"] is not None},
    }


def save_profile(profile: dict) -> Dict[str, object]:
    url = write_url()
    if not url:
        raise ConnectionError("PROFILE_DATABASE_URL is not set in the .env file, so the profile cannot be saved.")
    rows = build_rows(profile, _skill_ids(), _occupation_ids())
    cur = rows["current_occupation_id"]
    now = datetime.now(timezone.utc)
    try:
        with psycopg.connect(url, connect_timeout=10) as conn:  # commit ao sair do bloco, rollback se der erro
            number = conn.execute("SELECT nextval('user_profiles_seq')").fetchone()[0]
            profile_id = f"CV{number:02d}"
            record = {**profile, "profileId": profile_id, "submittedAt": now.isoformat(timespec="milliseconds")}
            conn.execute(
                "INSERT INTO user_profiles (profile_id, submitted_at, current_occupation_id, occupation_label, data) "
                "VALUES (%s, %s, %s, %s, %s::jsonb)",
                (profile_id, now, None if cur is None else str(cur), profile.get("occupation", ""),
                 json.dumps(record, ensure_ascii=False)),
            )
            for r in rows["skills"]:
                conn.execute(
                    "INSERT INTO user_profile_skills (profile_id, skill_label, skill_id, rating, is_strength, origin) "
                    "VALUES (%s, %s, %s, %s, %s, %s)",
                    (profile_id, r["label"], None if r["skill_id"] is None else str(r["skill_id"]),
                     r["rating"], r["is_strength"], r["origin"]),
                )
            for t in rows["targets"]:
                conn.execute(
                    "INSERT INTO user_profile_targets (profile_id, occupation_label, occupation_id) "
                    "VALUES (%s, %s, %s) ON CONFLICT DO NOTHING",
                    (profile_id, t["label"], None if t["occupation_id"] is None else str(t["occupation_id"])),
                )
    except psycopg.Error as error:  # banco fora do ar, permissão, tabela inexistente...
        raise ConnectionError(f"the database rejected the profile ({type(error).__name__}: {error}).") from error

    local = now.astimezone()
    offset = local.strftime("%z")
    return {
        "profileId": profile_id,
        "submittedAt": record["submittedAt"],
        "submittedDate": local.strftime("%Y-%m-%d"),
        "submittedTime": local.strftime("%H:%M:%S"),
        "timeZone": f"UTC{offset[:3]}:{offset[3:]}",
        "file": "Neon · user_profiles",
        "currentOccupationId": cur,
        "userSkills": rows["user_skills"],
        "userSkillRatings": rows["user_skill_ratings"],
        "allRatings": rows["all_ratings"],
    }


@st.cache_data(ttl=10, show_spinner=False)
def write_problem() -> str:
    """Vazio se dá para gravar; senão, o que está errado."""
    url = write_url()
    if not url:
        return "PROFILE_DATABASE_URL is not set in the .env file, so the profile cannot be submitted yet."
    try:
        with psycopg.connect(url, connect_timeout=5) as conn:
            conn.execute("SELECT 1")
    except psycopg.Error as error:
        return f"The database is not reachable, so the profile cannot be submitted yet ({type(error).__name__})."
    return ""