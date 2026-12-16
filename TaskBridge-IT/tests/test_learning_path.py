import pandas as pd

from dashboard2 import analytics as A
from dashboard2 import courses as C


def target():
    return pd.DataFrame([
        # skill_id, skill, description, skill_type, reuse_level, is_ai_related, relation_type
        ("S1", "ETL processes", "", "knowledge", "x", False, "essential"),
        ("S2", "manage data pipelines", "", "skill/competence", "x", False, "essential"),
        ("S3", "Python", "", "skill/competence", "x", False, "essential"),
        ("S4", "data visualisation", "", "skill/competence", "x", False, "optional"),
        ("S5", "C", "", "knowledge", "x", False, "optional"),
    ], columns=["skill_id", "skill", "description", "skill_type",
                "reuse_level", "is_ai_related", "relation_type"])


def test_default_ratings_use_current_occupation():
    r = A.default_ratings(target(), ["S3"])
    assert r == {"S1": 0, "S2": 0, "S3": 3, "S4": 0, "S5": 0}


def test_priority_formula():
    gap = A.skill_gap(target(), {"S1": 0, "S2": 2, "S3": 4, "S4": 2, "S5": 0})
    p = dict(zip(gap["skill_id"], gap["priority"]))
    assert p["S1"] == 3.0      # essential, no knowledge
    assert p["S2"] == 1.5      # essential, rating 2 -> half the gap
    assert p["S3"] == 0.0      # already strong
    assert p["S4"] == 0.5      # optional, rating 2
    assert gap.iloc[0]["skill_id"] == "S1"   # sorted by priority


def test_demand_raises_priority():
    gap = A.skill_gap(target(), {s: 0 for s in "S1 S2 S3 S4 S5".split()},
                      demand={"S4": 1.0})
    assert dict(zip(gap["skill_id"], gap["priority"]))["S4"] == 3.0


def test_status_and_readiness():
    gap = A.skill_gap(target(), {"S1": 0, "S2": 2, "S3": 3, "S4": 4, "S5": 1})
    status = dict(zip(gap["skill_id"], gap["status"]))
    assert status == {"S1": "New skill", "S2": "Develop further", "S3": "Mostly covered",
                      "S4": "Already strong", "S5": "New skill"}
    ready = A.readiness(gap)
    assert round(ready["essential"], 3) == round(1 / 3, 3)   # only S3 of S1-S3
    assert ready["all"] == 2 / 5


def test_learning_path_stages_and_order():
    gap = A.skill_gap(target(), {"S1": 0, "S2": 0, "S3": 4, "S4": 0, "S5": 2})
    path = A.learning_path(gap)
    assert list(path["skill_id"]) == ["S1", "S2", "S4", "S5"]   # S3 covered -> left out
    assert list(path["stage"]) == [1, 2, 3, 3]
    assert list(path["step"]) == [1, 2, 3, 4]


def test_focus_hides_only_optional_skills_without_tasks():
    gap = A.skill_gap(target(), {s: 0 for s in "S1 S2 S3 S4 S5".split()})
    # tasks use S1 and S4; S2, S3 (essential) must stay, S5 (optional) is hidden
    hidden = A.hidden_optional(gap, {"S1", "S4"}, have_task_data=True)
    assert hidden == {"S5"}
    path = A.learning_path(gap, hide=hidden)
    assert set(path["skill_id"]) == {"S1", "S2", "S3", "S4"}
    assert list(path["step"]) == [1, 2, 3, 4]          # renumbered
    # no task data for the role -> nothing can be judged -> nothing hidden
    assert A.hidden_optional(gap, set(), have_task_data=False) == set()


def test_empty_path_when_everything_covered():
    gap = A.skill_gap(target(), {s: 4 for s in "S1 S2 S3 S4 S5".split()})
    assert A.learning_path(gap).empty


def test_progress_share():
    assert A.progress_share(["Completed", "In progress", "Not started", "Completed"]) == 0.5
    assert A.progress_share([]) is None


def test_course_matching_uses_whole_names_and_skips_short_ones():
    path = A.learning_path(A.skill_gap(target(), {s: 0 for s in "S1 S2 S3 S4 S5".split()}))
    labels = pd.DataFrame({"skill_id": ["S1", "S5"], "label": ["extract transform load", "C"]})
    catalogue = pd.DataFrame([
        {"title": "Intro to Extract Transform Load", "provider": "A", "url": "u1",
         "skills": "", "duration_hours": 10},
        {"title": "Python for everyone", "provider": "B", "url": "u2",
         "skills": "data visualisation", "duration_hours": 20},
        {"title": "Cooking class", "provider": "C", "url": "u3",
         "skills": "pythonic recipes", "duration_hours": 5},
    ])
    m = C.match_courses(catalogue, path, labels)
    covers = dict(zip(m["title"], m["covers"]))
    assert covers["Intro to Extract Transform Load"] == ["S1"]
    assert sorted(covers["Python for everyone"]) == ["S3", "S4"]
    assert "Cooking class" not in covers      # "pythonic" is not "python", "C" too short


def test_precomputed_esco_mapping_is_used():
    path = A.learning_path(A.skill_gap(target(), {s: 0 for s in "S1 S2 S3 S4 S5".split()}))
    labels = pd.DataFrame({"skill_id": [], "label": []})
    catalogue = pd.DataFrame([
        # name does not match "manage data pipelines", but the tag was mapped to S2
        {"title": "Data Engineering Basics", "provider": "A", "url": "u",
         "skills": "Pipeline Orchestration", "esco_skill_ids": "S2;S9"},
        {"title": "Unrelated", "provider": "B", "url": "v",
         "skills": "Pottery", "esco_skill_ids": ""},
    ])
    m = C.match_courses(catalogue, path, labels)
    assert list(m["title"]) == ["Data Engineering Basics"]
    assert m.iloc[0]["covers"] == ["S2"]      # S9 is not in the path


def test_greedy_course_selection():
    path = A.learning_path(A.skill_gap(target(), {s: 0 for s in "S1 S2 S3 S4 S5".split()}))
    matches = pd.DataFrame([
        {"title": "big", "covers": ["S1", "S2", "S4"], "duration_hours": 30},
        {"title": "small", "covers": ["S1"], "duration_hours": 5},
        {"title": "py", "covers": ["S3"], "duration_hours": 8},
    ])
    chosen = C.select_courses(matches, path)
    assert list(chosen["title"]) == ["big", "py"]   # 'small' adds nothing new

