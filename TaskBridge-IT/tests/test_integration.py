from pathlib import Path
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest
from dashboard2 import jobs
from dashboard2.explore import load_roles
from dashboard2 import matching as M


ROOT = Path(__file__).resolve().parents[1]


def app(monkeypatch, page="AI impact"):
    for name in ("DATABASE_URL","JOOBLE_API_KEY","ROLE_EXPOSURE_CSV","OPENAI_EXPOSURE_CSV"):
        monkeypatch.setenv(name, "")
    a = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
    return a.radio[0].set_value(page).run()   # the app opens on Profile; most tests start on AI impact


def test_impact_and_filters(monkeypatch):
    a = app(monkeypatch)
    assert not a.exception and not a.error
    raw = pd.read_csv(ROOT / "cleaning_data/ONET_task_ai_exposure.csv")
    d = raw[raw.canonical_title_onet == "Data Scientists"]
    score, w = d.openai_exposure_score, d.antropic_task_exposure_score
    assert [m.value for m in a.metric[:2]] == [f"{score.mean():.3f}",f"{(score*w).sum()/w.sum():.3f}"]
    assert len(a.get("plotly_chart")) == 2
    a.text_input[0].set_value("impossible search xyz").run()
    assert not a.exception and a.info
    a.text_input[0].set_value("").run()
    a.selectbox[1].select_index(1).run()
    next(b for b in a.button if b.key.startswith('d1_priority_')).click().run()
    assert not a.exception and a.selectbox[1].value == "All"


def test_explore_and_return(monkeypatch):
    a = app(monkeypatch)
    a.radio[0].set_value("Career pathways").run()
    assert not a.exception and a.dataframe[0].value.rating.isna().all()
    assert len(a.get("link_button")) == 2
    a.get("segmented_control")[0].set_value("Explore other roles").run()
    key = "career_False_2511.3_sim"   # the target chosen in the list beside the best match
    assert not a.exception and a.session_state[key] == "2511.4"
    side = [b for b in a.button if "_sim_btn_" in b.key]
    assert len(side) == 7                      # best match + 6 others, ordered by skill similarity
    side[2].click().run()
    pick = a.session_state[key]
    assert not a.exception and pick != "2511.4"
    a.radio[0].set_value("AI impact").run()
    a.radio[0].set_value("Career pathways").run()
    assert not a.exception and a.session_state[key] == pick


def test_partial_plan(monkeypatch):
    a = app(monkeypatch)
    a.radio[0].set_value("Career pathways").run()
    d = a.dataframe[0].value
    a.session_state["ratings_False_2511.3"] = {s:1 for s in d.skill_id[:4]}
    a.run()
    assert not a.exception and not a.error
    assert len(a.get("download_button")) == 1
    assert a.metric[1].value == "4"


def test_job_failure(monkeypatch):
    monkeypatch.setenv("JOOBLE_API_KEY","test-only")
    def unavailable(*args, **kwargs):
        raise TimeoutError
    monkeypatch.setattr(jobs, "search_jooble", unavailable)
    a = AppTest.from_string("from dashboard2.page import vacancies; vacancies('Analyst')", default_timeout=45).run()
    a.button[0].click().run()
    assert a.warning and not a.exception and len(a.get("link_button")) == 2


def test_matching_math():
    df = load_roles(False)
    matrix, ids, _ = M.build_matrix(M.map_weights(df))
    import numpy as np
    x = matrix.toarray()
    i = ids.index("2511.3")
    top, scores = M.recommend(matrix, i, 7)
    assert i not in top
    for j,s in zip(top,scores):
        assert s == pytest.approx((x[i] @ x[j]) / (np.linalg.norm(x[i])*np.linalg.norm(x[j])))
    assert M.too_exposed_mask([.6,.6,.4,np.nan],0,True).tolist()==[True,True,False,True]


def test_catalogue_and_plan(monkeypatch):
    a = app(monkeypatch)
    a.radio[0].set_value("Career pathways").run()
    a.get("segmented_control")[0].set_value("Explore other roles").run()
    a.session_state["ratings_False_2511.4"] = {"data science": 1, "statistics": 2}
    a.run()
    assert not a.exception and not a.error
    courses = next(x.value for x in a.dataframe if "url" in x.value)
    assert courses.url.str.contains("coursera.org").all()
    assert a.slider
    a.slider[0].set_value(7).run()
    assert not a.exception


def test_neon_unavailable(monkeypatch):
    a = app(monkeypatch)
    monkeypatch.setenv("DATABASE_URL","invalid-dsn")
    a.toggle[0].set_value(True).run()
    assert a.error and not a.exception
    a.toggle[0].set_value(False).run()
    assert not a.error and a.metric


def test_short_course_time():
    from dashboard2.sections import study_time
    assert study_time(1, 5) == "1 h · under 1 week"
    assert study_time(5, 5) == "5 h · 1.0 week"
    assert study_time(0, 5) == "Unavailable"


@pytest.mark.parametrize("key,goal", [("go_school","Grow in my role"), ("go_explore","Explore other roles")])
def test_guided_navigation(monkeypatch, key, goal):
    a = app(monkeypatch)
    original = a.selectbox[0].value
    a.button(key=key).click().run()
    assert not a.exception and a.selectbox[0].value is None
    a.selectbox[0].select("2511.3").run()
    assert a.get("segmented_control")[0].value == goal
    assert len(a.selectbox) == (2 if key == "go_explore" else 1)
    a.button(key="back_impact").click().run()
    assert not a.exception and a.selectbox[0].value == original


def test_summary_coverage():
    from dashboard1.employee_view import task_summary
    assert "8 of the 16" in task_summary(pd.Series([8,8,0,0]),16,16)
    assert "Unassessed tasks: 2" in task_summary(pd.Series([0,2,1,2]),3,5)
    assert "enough evidence" in task_summary(pd.Series([0,0,0,8]),0,8)
    assert "Smaller benefits" in task_summary(pd.Series([0,0,3,0]),3,3)


def test_snapshot_focus_scope():
    from dashboard2.focus import snapshot_links
    df = load_roles(False)
    links = snapshot_links()
    assert len(links) == 18570 and links.occupation_id.nunique() == 393
    assert links.validation.eq("candidate").all()
    assert links.task_description.notna().all()
    assert not links.duplicated(["occupation_id","skill_id","task_id"]).any()
    assert len(df.merge(links, on=["occupation_id","skill_id"])) == len(links)


def test_all_optional_roundtrip(monkeypatch):
    a = app(monkeypatch)
    a.radio[0].set_value("Career pathways").run()
    a.get("segmented_control")[0].set_value("Explore other roles").run()
    assert len(a.dataframe[0].value) == 67
    assert (a.dataframe[0].value.relation_type == "essential").sum() == 63
    key = "False_2511.4"
    a.session_state["ratings_"+key] = {"data engineering":1,"computer simulation":1}
    a.run()
    def steps():
        return next(x.value for x in a.dataframe if "step" in x.value)
    assert len(steps()) == 1
    a.toggle(key="all_"+key).set_value(True).run()
    assert len(a.dataframe[0].value) == 97 and len(steps()) == 2
    assert len([e for e in a.expander if e.label.startswith("Stage ")]) == 2
    a.toggle(key="all_"+key).set_value(False).run()
    assert len(steps()) == 1 and not a.exception
    assert a.session_state["ratings_"+key]["computer simulation"] == 1


def test_unlinked_occupation_keeps_every_skill(monkeypatch):
    a = app(monkeypatch)
    a.radio[0].set_value("Career pathways").run()
    a.selectbox[0].select("2511.20").run()
    assert not a.exception
    assert len(a.dataframe[0].value) == len(load_roles(False).query("occupation_id == '2511.20'"))
    assert not any(t.label.startswith("Include all") for t in a.toggle)


def test_profile_feeds_career_pathways(monkeypatch):
    """The occupation and the ratings from the profile form reach Dashboard 2."""
    for name in ("DATABASE_URL", "JOOBLE_API_KEY", "ROLE_EXPOSURE_CSV", "OPENAI_EXPOSURE_CSV"):
        monkeypatch.setenv(name, "")
    a = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60)
    a.session_state["workspace"] = "Career pathways"
    a.session_state["profile_id"] = "CV01"
    a.session_state["current_occupation_id"] = "2511.4"
    a.session_state["user_all_ratings"] = {"data science": 2, "statistics": 0}
    a.run()
    assert not a.exception and not a.error
    assert any(m.value.startswith("**Current occupation** · ") for m in a.markdown)
    ratings = a.session_state["ratings_False_2511.4"]
    assert ratings["data science"] == 2 and ratings["statistics"] == 0     # 0 is kept as "no knowledge"
    assert any("not rated yet" in m.value for m in a.markdown)             # the other skills still need a rating