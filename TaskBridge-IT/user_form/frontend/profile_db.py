"""
Grava o perfil do formulário no Neon (em vez do backend de arquivos JSON).

Usa a mesma conexão do job matching: .streamlit/secrets.toml -> [connections.neon].
Devolve o mesmo dicionário que o backend devolvia (profileId, submittedDate, ...),
mais as chaves que o job matching lê da sessão:
    currentOccupationId, userSkills, userSkillRatings
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Dict, List, Optional

import streamlit as st
from sqlalchemy import text

MIN_RATING_AS_HAS = 1  # rating 0 = "não tenho a skill"; 1 a 4 conta como tem


def _conn():
    return st.connection("neon", type="sql")


def _norm(value: str) -> str:
    return " ".join(str(value).lower().split())


@st.cache_data(ttl=3600, show_spinner=False)
def _skill_ids() -> Dict[str, object]:
    """{nome normalizado: skill_id} da tabela skills (id no tipo original do banco)."""
    df = _conn().query("SELECT id AS skill_id, preferred_label FROM skills", ttl=3600)
    return {_norm(r.preferred_label): r.skill_id for r in df.itertuples()}


@st.cache_data(ttl=3600, show_spinner=False)
def _occupation_ids() -> Dict[str, object]:
    """{título normalizado: occupations.id}, lido da tabela occupations."""
    df = _conn().query("SELECT id AS occupation_id, title FROM occupations WHERE title IS NOT NULL", ttl=3600)
    return {_norm(r.title): r.occupation_id for r in df.itertuples()}


def build_rows(profile: dict, skill_ids: Dict[str, object], occ_ids: Dict[str, object]) -> dict:
    """Parte pura (sem banco): transforma o perfil nas linhas das três tabelas."""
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
    }


def save_profile(profile: dict) -> Dict[str, object]:
    rows = build_rows(profile, _skill_ids(), _occupation_ids())
    cur = rows["current_occupation_id"]
    now = datetime.now(timezone.utc)
    try:
        with _conn().session as s:
            number = s.execute(text("SELECT nextval('user_profiles_seq')")).scalar_one()
            profile_id = f"CV{number:02d}"
            record = {**profile, "profileId": profile_id, "submittedAt": now.isoformat(timespec="milliseconds")}
            s.execute(
                text(
                    "INSERT INTO user_profiles (profile_id, submitted_at, current_occupation_id, occupation_label, data) "
                    "VALUES (:pid, :ts, :occ, :label, CAST(:data AS jsonb))"
                ),
                {
                    "pid": profile_id,
                    "ts": now,
                    "occ": None if cur is None else str(cur),
                    "label": profile.get("occupation", ""),
                    "data": json.dumps(record, ensure_ascii=False),
                },
            )
            for r in rows["skills"]:
                s.execute(
                    text(
                        "INSERT INTO user_profile_skills (profile_id, skill_label, skill_id, rating, is_strength, origin) "
                        "VALUES (:pid, :label, :sid, :rating, :strength, :origin)"
                    ),
                    {
                        "pid": profile_id,
                        "label": r["label"],
                        "sid": None if r["skill_id"] is None else str(r["skill_id"]),
                        "rating": r["rating"],
                        "strength": r["is_strength"],
                        "origin": r["origin"],
                    },
                )
            for t in rows["targets"]:
                s.execute(
                    text(
                        "INSERT INTO user_profile_targets (profile_id, occupation_label, occupation_id) "
                        "VALUES (:pid, :label, :oid) ON CONFLICT DO NOTHING"
                    ),
                    {
                        "pid": profile_id,
                        "label": t["label"],
                        "oid": None if t["occupation_id"] is None else str(t["occupation_id"]),
                    },
                )
            s.commit()
    except Exception as error:  # banco fora do ar, permissão, tabela inexistente...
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
    }


def load_profile_for_session(profile_id: str) -> Optional[dict]:
    """Para as páginas seguintes: refaz as chaves da sessão a partir do banco (ex.: após atualizar a página)."""
    conn = _conn()
    head = conn.query(
        "SELECT current_occupation_id FROM user_profiles WHERE profile_id = :p", params={"p": profile_id}, ttl=0
    )
    if head.empty:
        return None
    sk = conn.query(
        "SELECT skill_id, rating FROM user_profile_skills "
        "WHERE profile_id = :p AND skill_id IS NOT NULL AND rating >= :m",
        params={"p": profile_id, "m": MIN_RATING_AS_HAS},
        ttl=0,
    )
    # No banco do perfil os ids são texto; devolve no tipo original das tabelas skills/occupations.
    native_skill = {str(v): v for v in _skill_ids().values()}
    native_occ = {str(v): v for v in _occupation_ids().values()}
    ids = [native_skill.get(str(i), i) for i in sk["skill_id"]]
    cur = head.iloc[0, 0]
    return {
        "current_occupation_id": None if cur is None else native_occ.get(str(cur), cur),
        "user_skills": ids,
        "user_skill_ratings": {i: int(r) for i, r in zip(ids, sk["rating"])},
    }
