"""build_rows turns a submitted profile into table rows and the session keys the dashboards read."""
from profile_form.db import build_rows

SKILLS = {"python": "S1", "sql": "S2", "machine learning": "S3"}
OCCS = {"data scientist": "OCC_A", "software developer": "OCC_B"}


def profile(**changes):
    base = {
        "occupationId": "OCC_A", "occupation": "Data scientist",
        "skills": [{"label": "Python", "origin": "added"}, {"label": "SQL", "origin": "added"},
                   {"label": "My own thing", "origin": "custom"}],
        "ratings": {"Python": 4, "SQL": 0, "My own thing": 3, "Machine learning": 1, "AI literacy": 2},
        "topSkills": ["Python"],
        "targetOccupations": [{"label": "Software developer", "custom": False},
                              {"label": "Not sure", "custom": False}, {"label": "Poet", "custom": True}],
    }
    return {**base, **changes}


def test_only_ratings_1_to_4_count_as_having_the_skill():
    rows = build_rows(profile(), SKILLS, OCCS)
    assert sorted(rows["user_skills"]) == ["S1", "S3"]          # SQL (0) is out
    assert rows["user_skill_ratings"] == {"S1": 4, "S3": 1}


def test_all_ratings_keeps_zero_for_dashboard_2():
    rows = build_rows(profile(), SKILLS, OCCS)
    assert rows["all_ratings"] == {"S1": 4, "S2": 0, "S3": 1}


def test_skills_not_in_the_catalogue_have_no_id_and_never_count():
    rows = build_rows(profile(), SKILLS, OCCS)
    unknown = {r["label"]: r for r in rows["skills"] if r["skill_id"] is None}
    assert set(unknown) == {"My own thing", "AI literacy"}
    assert "None" not in str(rows["user_skills"])


def test_not_sure_is_not_a_target_and_free_text_has_no_id():
    rows = build_rows(profile(), SKILLS, OCCS)
    assert rows["targets"] == [{"label": "Software developer", "occupation_id": "OCC_B"},
                               {"label": "Poet", "occupation_id": None}]


def test_current_occupation_is_the_form_id_or_the_title_lookup():
    assert build_rows(profile(), SKILLS, OCCS)["current_occupation_id"] == "OCC_A"
    assert build_rows(profile(occupationId="", occupation="Software developer"), SKILLS, OCCS)["current_occupation_id"] == "OCC_B"
    assert build_rows(profile(occupationId="other", occupation="Other"), SKILLS, OCCS)["current_occupation_id"] is None


def test_strength_flag():
    rows = {r["label"]: r for r in build_rows(profile(), SKILLS, OCCS)["skills"]}
    assert rows["Python"]["is_strength"] and not rows["SQL"]["is_strength"]