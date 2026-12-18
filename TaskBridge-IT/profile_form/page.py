"""
TaskBridge IT: employee profile form, as a page of the TaskBridge app (Streamlit).

render_profile() is called from app.py when the "Profile" workspace is selected.
The form is a 7-step wizard. All answers live in st.session_state.pf_data, a dict
with the same fields as the saved profile. Widgets never own the answers: each one
is seeded from that dict when it is drawn and copied back into it, so answers
survive moving between steps (Streamlit forgets the state of widgets that are not
drawn in a run). The form's own keys all start with pf_ (or are widget keys) so
they do not clash with the dashboards.

On submit the profile goes to Neon (db.py) and these keys are left in the session
for the dashboards: profile_id, current_occupation_id, user_skills (skill ids with
rating 1-4), user_skill_ratings ({skill_id: rating}, 1-4 only) and user_all_ratings
({skill_id: rating}, 0 included).
"""

from __future__ import annotations

import copy
import re
import uuid
from typing import Any, Callable, Dict, List, Optional

import streamlit as st
import streamlit.components.v1 as components

from ui import navigate

from . import data as api
from . import db

STEPS = [
    ("Consent", "Privacy & permissions"),
    ("CV", "Upload your CV"),
    ("Role", "Your current role"),
    ("Skills", "Skills from your CV"),
    ("Ratings", "Rate your skill level"),
    ("Interests", "What you'd like to do next"),
    ("Review", "Check and submit"),
]
RATING_LABELS = ["None", "Awareness", "Guided", "Independent", "Advanced"]
MAX_SKILLS = 15
MAX_TARGET_OCCUPATIONS = 5
MAX_AI_ROLES = 3
MAX_GENERAL_INTERESTS = 5
MAX_STRENGTHS = 3
MAX_CV_BYTES = 5 * 1024 * 1024

ss = st.session_state


# ---------------------------------------------------------------------------
# Form state
# ---------------------------------------------------------------------------


def new_language() -> dict:
    # _uid keys the row's widgets; it is dropped when the profile is saved.
    return {"language": "", "other": "", "level": "", "preferred": False, "fromCv": False, "_uid": uuid.uuid4().hex}


def initial_data() -> dict:
    """Empty profile. Key order is the key order of the saved JSON."""
    return {
        "profileId": "",
        "consent": False,
        "hrView": False,
        "cvName": "",
        "skipCv": False,
        "area": "",
        "occupationId": "",
        "occupation": "",
        "occupationOther": "",
        "tasks": [],
        "jobTitle": "",
        "seniority": "",
        "totalYears": "",
        "occupationYears": "",
        "qualification": "",
        "study": "",
        "certifications": "",
        "languages": [new_language()],
        "department": "",
        "skills": [],
        "skillsChecked": False,
        "targetOccupations": [],
        "ratings": {},
        "topSkills": [],
        "aiFamiliarity": "",
        "aiInterest": "",
        "aiRoles": [],
        "aiRoleOther": "",
        "generalInterests": [],
        "generalInterestOther": "",
    }


def init_state() -> None:
    defaults = {
        "pf_data": initial_data,
        "pf_step": lambda: 0,
        "pf_errors": dict,
        "pf_submitted": lambda: False,
        "pf_saved": dict,  # the backend's record of the submitted profile: ID, file, date and time
        "pf_cv_uploads": lambda: 0,  # bumped to give the CV uploader a fresh, empty widget
        "pf_scroll_top": lambda: False,
        "pf_bindings": dict,  # widget key -> function that copies its value into the form data
    }
    for key, make in defaults.items():
        if key not in ss:
            ss[key] = make()


def D() -> dict:
    return ss.pf_data


def bind(key: str, setter: Callable[[Any], None], seed: Any) -> str:
    """Seed a widget from the form data (if Streamlit has no value for it) and register its setter."""
    if key not in ss:
        ss[key] = seed
    ss.pf_bindings[key] = setter
    return key


def flush() -> None:
    """Copy every bound widget's current value into the form data."""
    for key, setter in list(ss.pf_bindings.items()):
        if key in ss:
            setter(ss[key])
        else:
            del ss.pf_bindings[key]


def set_field(name: str, value: Any) -> None:
    """Change a field from a callback and forget its widget's now-stale value."""
    D()[name] = value
    ss.pop(f"field_{name}", None)


def field_setter(name: str, convert: Callable[[Any], Any]) -> Callable[[Any], None]:
    def setter(value: Any) -> None:
        D()[name] = convert(value)

    return setter


def text_field(name: str, text: str, **kwargs) -> str:
    key = bind(f"field_{name}", field_setter(name, lambda v: v or ""), D()[name])
    return st.text_input(text, key=key, **kwargs)


def select_field(name: str, text: str, options: List[str], **kwargs) -> Optional[str]:
    key = bind(f"field_{name}", field_setter(name, lambda v: v or ""), D()[name] or None)
    if ss[key] is not None and ss[key] not in options:
        ss[key] = None
    return st.selectbox(text, options, key=key, **kwargs)


def radio_field(name: str, text: str, options: List[str], **kwargs) -> Optional[str]:
    key = bind(f"field_{name}", field_setter(name, lambda v: v or ""), D()[name] or None)
    return st.radio(text, options, key=key, horizontal=True, **kwargs)


def number_field(name: str, text: str, **kwargs) -> Optional[int]:
    # Stored as a string ("8"), like the profiles already in datasets/profiles.
    value = D()[name]
    key = bind(
        f"field_{name}",
        field_setter(name, lambda v: "" if v is None else str(int(v))),
        int(float(value)) if value else None,
    )
    return st.number_input(text, key=key, min_value=0, max_value=70, step=1, **kwargs)


def checkbox_field(name: str, text: str, **kwargs) -> bool:
    key = bind(f"field_{name}", field_setter(name, bool), D()[name])
    return st.checkbox(text, key=key, **kwargs)


def with_flush(callback: Callable[..., None]) -> Callable[..., None]:
    """Widget callbacks run before the script: flush first so they see the newest answers."""

    def run(*args):
        flush()
        callback(*args)

    return run


# ---------------------------------------------------------------------------
# Text helpers
# ---------------------------------------------------------------------------

_MARKDOWN_SPECIAL = re.compile(r"([\\`*_\[\]$<>~|])")


def md(text: str) -> str:
    """Escape data (skill names, task statements...) before it goes into Streamlit markdown."""
    return _MARKDOWN_SPECIAL.sub(r"\\\1", text)


def label(text: str, required: bool = False, from_cv: bool = False) -> str:
    if required:
        text += " :red[\\*]"
    if from_cv:
        text += " :violet-badge[From CV]"
    return text


def section_title(title: str, intro: str) -> None:
    st.markdown(f"## {title}")
    st.markdown(f":gray[{intro}]")


def field_error(*names: str) -> bool:
    for name in names:
        if name in ss.pf_errors:
            st.markdown(f":red[{md(ss.pf_errors[name])}]")
            return True
    return False


def hint(text: str, *error_names: str) -> None:
    """A hint under a field, replaced by the field's error when there is one."""
    if not field_error(*error_names):
        st.caption(text)


# ---------------------------------------------------------------------------
# Validation, navigation and submit
# ---------------------------------------------------------------------------


def language_name(row: dict) -> str:
    return (row["other"] if row["language"] == "Other" else row["language"]).strip()


def to_number(value: str) -> float:
    try:
        return float(value or 0)
    except ValueError:
        return 0.0


def validate(step: int) -> Dict[str, str]:
    d = D()
    e: Dict[str, str] = {}
    if step == 0 and not d["consent"]:
        e["consent"] = "You must agree before you can continue."
    if step == 2:
        if not d["occupation"]:
            e["occupation"] = "Choose your occupation."
        if d["occupation"] == "Other" and not d["occupationOther"].strip():
            e["occupationOther"] = "Enter your occupation."
        if not d["jobTitle"].strip():
            e["jobTitle"] = "Enter your current job title."
        if not d["totalYears"]:
            e["totalYears"] = "Enter your total years of experience."
        if to_number(d["occupationYears"]) > to_number(d["totalYears"]):
            e["occupationYears"] = "Years in this occupation cannot exceed total experience."
        if not d["qualification"]:
            e["qualification"] = "Select your highest qualification."
        if not d["certifications"].strip():
            e["certifications"] = "Enter certifications or “None”."
        if not d["languages"]:
            e["languages"] = "Add at least one language."
        else:
            names = set()
            for row in d["languages"]:
                name = language_name(row)
                if not name:
                    e["languages"] = "Choose a language or remove this row."
                elif name.lower() in names:
                    e["languages"] = f"You've already added {name}."
                names.add(name.lower())
            preferred = [row for row in d["languages"] if row["preferred"]]
            if len(preferred) != 1:
                e["languagePreferred"] = "Mark one language as preferred at work."
            elif not preferred[0]["level"]:
                e["languageLevel"] = f"Choose your level for {language_name(preferred[0])}."
    if step == 3:
        if len(d["skills"]) < 3:
            e["skills"] = "Add at least 3 skills."
        if any(skill["origin"] == "cv" for skill in d["skills"]) and not d["skillsChecked"]:
            e["skillsChecked"] = "Confirm that you have checked the CV skills."
    if step == 4:
        own = [skill["label"] for skill in d["skills"]]
        details = api.occupation_details(d["occupationId"])
        visible = own + [skill for skill, _ in api.rating_skill_rows(details, own)]
        if any(skill not in d["ratings"] for skill in visible):
            e["ratings"] = "Rate every skill before continuing. No ratings have been pre-selected."
        if not 1 <= len(d["topSkills"]) <= MAX_STRENGTHS:
            e["topSkills"] = "Mark 1–3 skills as strengths."
    if step == 5:
        if not d["aiFamiliarity"]:
            e["aiFamiliarity"] = "Choose how familiar you are."
        if not d["aiInterest"]:
            e["aiInterest"] = "Choose Yes or No."
        if d["aiInterest"] == "Yes":
            if not d["aiRoles"]:
                e["aiRoles"] = "Choose at least one role."
            if "other" in d["aiRoles"] and not d["aiRoleOther"].strip():
                e["aiRoleOther"] = "Enter the other role."
    return e


def go_to(step: int) -> None:
    flush()
    ss.pf_errors = {}
    ss.pf_step = step
    ss.pf_scroll_top = True


def next_step() -> None:
    flush()
    ss.pf_errors = validate(ss.pf_step)
    if not ss.pf_errors:
        ss.pf_step = min(len(STEPS) - 1, ss.pf_step + 1)
    ss.pf_scroll_top = True


def export_profile() -> dict:
    profile = copy.deepcopy(D())
    profile["languages"] = [
        {k: v for k, v in row.items() if not k.startswith("_")} for row in profile["languages"]
    ]
    return profile


def submit() -> None:
    flush()
    # The sidebar lets people jump past steps, so check every step before saving.
    for step in range(len(STEPS) - 1):
        errors = validate(step)
        if errors:
            ss.pf_errors = errors
            ss.pf_step = step
            ss.pf_scroll_top = True
            return
    try:
        ss.pf_saved = api.save_profile(export_profile())
    except (OSError, ValueError) as error:
        ss.pf_errors = {"save": f"The profile could not be saved: {error}"}
        return
    # Chaves que o job matching lê (ver README): ids do banco, só skills com rating 1-4.
    ss["profile_id"] = ss.pf_saved["profileId"]
    ss["current_occupation_id"] = ss.pf_saved["currentOccupationId"]
    ss["user_skills"] = ss.pf_saved["userSkills"]
    ss["user_skill_ratings"] = ss.pf_saved["userSkillRatings"]
    ss["user_all_ratings"] = ss.pf_saved["allRatings"]
    ss.pf_errors = {}
    ss.pf_submitted = True
    ss.pf_scroll_top = True


FORM_KEY_PREFIXES = (
    "pf_", "field_", "lang_", "skill_", "rate_", "top_", "task_", "ai_role_", "nav_", "edit_",
    "cv_upload_", "suggest_", "show_all_skills", "target_occupations", "general_interests",
)
PROFILE_KEYS = ("profile_id", "current_occupation_id", "user_skills", "user_skill_ratings", "user_all_ratings")


def start_new_profile() -> None:
    """Forget this form and the profile it produced; the dashboards' own state is left alone."""
    for key in list(ss.keys()):
        if key.startswith(FORM_KEY_PREFIXES) or key in PROFILE_KEYS:
            del ss[key]


# ---------------------------------------------------------------------------
# Step 1: consent
# ---------------------------------------------------------------------------


def step_consent() -> None:
    section_title(
        "Privacy and consent",
        "Please review how TaskBridge uses your information. You stay in control of your profile.",
    )
    st.info(
        "**Your privacy at a glance**\n\n"
        "- Your information is used only to support your career development and learning.\n"
        "- It will not be used to make promotion, salary, performance or redundancy decisions.\n"
        "- You can view, correct, download or delete your information at any time.",
        icon=":material/lock:",
    )
    with st.container(border=True):
        checkbox_field(
            "consent",
            label("**I have read the privacy summary and agree to create my profile.**", required=True),
        )
        field_error("consent")
    with st.container(border=True):
        checkbox_field("hrView", "**HR and Learning & Development may view my profile**")
        st.caption("Optional. You can change this permission later.")


# ---------------------------------------------------------------------------
# Step 2: CV
# ---------------------------------------------------------------------------


def cv_uploaded(key: str) -> None:
    file = ss.get(key)
    if file is not None and file.size <= MAX_CV_BYTES:
        D()["cvName"] = file.name
        D()["skipCv"] = False
    ss.pf_cv_uploads += 1  # show an empty uploader again; the file card below names the CV


def remove_cv() -> None:
    D()["cvName"] = ""


def skip_cv() -> None:
    D()["skipCv"] = True
    D()["cvName"] = ""
    D()["languages"] = [new_language()]
    ss.pop("lang_preferred", None)


def step_cv() -> None:
    d = D()
    section_title(
        "Add your CV",
        "We can use your CV to pre-fill your profile. You’ll review everything before submitting.",
    )
    if d["cvName"] and not d["skipCv"]:
        with st.container(border=True):
            name, remove = st.columns([5, 1], vertical_alignment="center")
            name.markdown(f":material/description: **{md(d['cvName'])}**  \n:green[Ready to use]")
            remove.button("Remove", on_click=remove_cv, type="tertiary")

    key = f"cv_upload_{ss.pf_cv_uploads}"
    st.file_uploader(
        "Replace your CV" if d["cvName"] else "Upload your CV",
        type=["pdf", "docx"],
        key=key,
        on_change=cv_uploaded,
        args=(key,),
        help="PDF or DOCX, up to 5 MB",
    )
    st.caption("OR")
    st.button(
        "Continue without a CV",
        on_click=skip_cv,
        type="primary" if d["skipCv"] else "secondary",
        icon=":material/check:" if d["skipCv"] else None,
        width="stretch",
    )
    st.caption(
        ":material/lock: Your CV is encrypted and used only to populate your profile. "
        "You can remove it at any time."
    )


# ---------------------------------------------------------------------------
# Step 3: role
# ---------------------------------------------------------------------------


def area_changed() -> None:
    set_field("occupationId", "")
    set_field("occupation", "")
    set_field("tasks", [])


def occupation_changed() -> None:
    occupation_id = D()["occupationId"]
    occupation = api.load_options()["occupationsById"].get(occupation_id)
    D()["occupation"] = "Other" if occupation_id == "other" else (occupation["title"] if occupation else "")
    D()["tasks"] = []


def find_language(uid: str) -> Optional[dict]:
    return next((row for row in D()["languages"] if row["_uid"] == uid), None)


def language_setter(uid: str, attr: str) -> Callable[[Any], None]:
    def setter(value: Any) -> None:
        row = find_language(uid)
        if row is None:
            return
        row[attr] = value or ""
        if attr == "language" and row["language"] != "Other":
            row["other"] = ""
            ss.pop(f"lang_{uid}_other", None)

    return setter


def add_language() -> None:
    D()["languages"].append(new_language())


def remove_language(uid: str) -> None:
    D()["languages"] = [row for row in D()["languages"] if row["_uid"] != uid]
    ss.pop("lang_preferred", None)


def set_preferred_language(uid: Optional[str]) -> None:
    for row in D()["languages"]:
        row["preferred"] = row["_uid"] == uid


def languages_section() -> None:
    d = D()
    st.markdown(label("**Languages**", required=True))
    st.caption("Mark the language you prefer to use at work and choose your level.")
    for row in d["languages"]:
        uid = row["_uid"]
        with st.container(border=True):
            language, level, remove = st.columns([6, 5, 1], vertical_alignment="bottom")
            with language:
                key = bind(f"lang_{uid}_language", language_setter(uid, "language"), row["language"] or None)
                st.selectbox("Language", api.LANGUAGES + ["Other"], key=key, placeholder="Choose language")
            with level:
                key = bind(f"lang_{uid}_level", language_setter(uid, "level"), row["level"] or None)
                st.selectbox("Level", api.LANGUAGE_LEVELS, key=key, placeholder="Choose level")
            remove.button(
                ":material/close:",
                key=f"lang_{uid}_remove",
                help="Remove this language",
                on_click=with_flush(remove_language),
                args=(uid,),
                type="tertiary",
            )
            if row["language"] == "Other":
                key = bind(f"lang_{uid}_other", language_setter(uid, "other"), row["other"])
                st.text_input("Which language?", key=key)
            if row["fromCv"]:
                st.markdown(":violet-badge[From CV]")
    st.button("Add language", icon=":material/add:", on_click=with_flush(add_language), type="tertiary")

    uids = [row["_uid"] for row in d["languages"]]
    if uids:
        preferred = next((row["_uid"] for row in d["languages"] if row["preferred"]), None)
        key = bind("lang_preferred", set_preferred_language, preferred)
        if ss[key] not in uids:
            ss[key] = preferred
        names = {row["_uid"]: language_name(row) or f"Language {i + 1}" for i, row in enumerate(d["languages"])}
        st.radio("Preferred at work", uids, key=key, horizontal=True, format_func=names.get)
    field_error("languages", "languagePreferred", "languageLevel")


def toggle_task(key: str, task: dict) -> None:
    tasks = [t for t in D()["tasks"] if t["text"] != task["text"]]
    if ss[key]:
        tasks.append({"id": task["id"], "text": task["text"]})
    D()["tasks"] = tasks


def task_picker() -> None:
    d = D()
    occupation_id = d["occupationId"]
    tasks = api.occupation_details(occupation_id)["tasks"]
    st.markdown("**Tasks in your role**")
    st.caption(md("Optional · Tick the tasks you do in your job. Task statements come from O*NET."))
    if not tasks:
        st.info("No task list is available for this occupation yet.")
        return
    search_col, count_col = st.columns([3, 1], vertical_alignment="center")
    query = search_col.text_input(
        "Search tasks",
        key=f"task_search_{occupation_id}",
        placeholder=f"Search {len(tasks)} tasks…",
        label_visibility="collapsed",
    )
    count_col.caption(f"**{len(d['tasks'])} of {len(tasks)} selected**")
    selected = {task["text"] for task in d["tasks"]}
    search = query.strip().lower()
    shown = 0
    with st.container(height=320):
        for index, task in enumerate(tasks):
            if search and search not in task["text"].lower():
                continue
            key = f"task_{occupation_id}_{index}"
            ss[key] = task["text"] in selected
            st.checkbox(md(task["text"]), key=key, on_change=toggle_task, args=(key, task))
            shown += 1
        if not shown:
            st.caption(f"No tasks match “{md(query)}”.")


def step_role() -> None:
    options = api.load_options()
    d = D()
    section_title("Your current role", "Check what we found in your CV and fill in any missing details.")

    by_id = options["occupationsById"]
    ids = [o["id"] for o in options["occupations"]]
    select_field(
        "occupationId",
        label("Occupation", required=True),
        ids + ["other"],
        format_func=lambda i: "Other" if i == "other" else by_id[i]["title"],
        placeholder="Search your occupation…",
        on_change=with_flush(occupation_changed),
    )
    hint("ESCO occupations", "occupation")

    if d["occupation"] == "Other":
        text_field("occupationOther", label("Your occupation", required=True))
        field_error("occupationOther")

    left, right = st.columns(2)
    with left:
        text_field("jobTitle", label("Current job title", required=True, from_cv=True))
        field_error("jobTitle")
    with right:
        select_field("seniority", "Seniority", api.SENIORITY_LEVELS, placeholder="Select an option")

    left, right = st.columns(2)
    with left:
        number_field("totalYears", label("Total years of experience", required=True, from_cv=True))
        field_error("totalYears")
    with right:
        number_field("occupationYears", "Years in this occupation")
        hint("Must not exceed total experience", "occupationYears")

    left, right = st.columns(2)
    with left:
        select_field(
            "qualification",
            label("Highest qualification", required=True, from_cv=True),
            api.QUALIFICATIONS,
            placeholder="Select an option",
        )
        field_error("qualification")
    with right:
        text_field("study", "Field of study")

    text_field(
        "certifications",
        label("Certifications", required=True, from_cv=True),
        placeholder="Enter “None” if not applicable",
    )
    field_error("certifications")

    languages_section()

    text_field("department", "Department")
    st.caption("Optional")

    if d["occupationId"] and d["occupationId"] != "other":
        task_picker()


# ---------------------------------------------------------------------------
# Step 4: skills
# ---------------------------------------------------------------------------


def add_skill(value: str) -> None:
    value = value.strip()
    if not value:
        return
    match = api.load_options()["skillByLower"].get(value.lower())
    skill_label = match or value
    skills = D()["skills"]
    if len(skills) < MAX_SKILLS and not any(s["label"].lower() == skill_label.lower() for s in skills):
        skills.append({"label": skill_label, "origin": "added" if match else "custom"})


def remove_skill(skill_label: str) -> None:
    d = D()
    d["skills"] = [s for s in d["skills"] if s["label"] != skill_label]
    d["ratings"].pop(skill_label, None)
    d["topSkills"] = [s for s in d["topSkills"] if s != skill_label]


def add_from_widget(key: str) -> None:
    value = ss.get(key)
    del ss[key]  # the widget comes back empty
    if value:
        add_skill(value)


def skill_badge(skill: Optional[dict]) -> str:
    if skill and skill["origin"] == "cv":
        return " :violet-badge[From CV]"
    if skill and skill["origin"] == "custom":
        return " :gray-badge[Custom]"
    return ""


def step_skills() -> None:
    options = api.load_options()
    d = D()
    details = api.occupation_details(d["occupationId"])
    has_cv_skills = any(skill["origin"] == "cv" for skill in d["skills"])
    section_title(
        "Check your skills",
        "We found these ESCO skills in your CV. Untick anything that doesn’t look right, then add what’s missing."
        if has_cv_skills
        else "Add at least three ESCO skills that best reflect your current experience.",
    )

    for skill in d["skills"]:
        key = f"skill_keep_{skill['label']}"
        ss[key] = True
        st.checkbox(
            f"**{md(skill['label'])}**{skill_badge(skill)}",
            key=key,
            on_change=remove_skill,
            args=(skill["label"],),
        )
    field_error("skills")

    added = {skill["label"].lower() for skill in d["skills"]}
    full = len(d["skills"]) >= MAX_SKILLS
    essential = [s for s in details["essentialSkills"] if s.lower() not in added]
    optional = [s for s in details["optionalSkills"] if s.lower() not in added]
    if essential or optional:
        st.markdown(f"**Suggested skills for {md(d['occupation'].lower())}**")
        show_all = ss.get("show_all_skills", False)
        if show_all:
            st.caption("Essential skills first, then optional ones, from ESCO. Click a skill to add it.")
            groups = [("Essential", essential, "suggest_essential"), ("Optional", optional, "suggest_optional")]
        else:
            st.caption("Essential ESCO skills for your occupation. Click a skill to add it.")
            groups = [("Essential", essential[:12], "suggest_essential")]
        for group, skills, key in groups:
            if skills:
                st.pills(
                    group,
                    skills,
                    key=key,
                    on_change=add_from_widget,
                    args=(key,),
                    disabled=full,
                    label_visibility="visible" if show_all else "collapsed",
                )
        if len(essential) > 12 or optional:
            st.toggle(f"Show all {len(essential) + len(optional)} skills for this occupation", key="show_all_skills")

    st.selectbox(
        "Add a missing skill",
        [s for s in options["skills"] if s.lower() not in added],
        index=None,
        key="skill_add",
        placeholder="Search ESCO skills, or type your own…",
        accept_new_options=True,
        on_change=add_from_widget,
        args=("skill_add",),
        disabled=full,
    )
    st.caption(
        f"{len(d['skills'])} of {MAX_SKILLS} skills added · pick from the ESCO list, or type your own if none fits"
    )

    if has_cv_skills:
        with st.container(border=True):
            checkbox_field("skillsChecked", "**I have checked this list**")
            field_error("skillsChecked")


# ---------------------------------------------------------------------------
# Step 5: ratings
# ---------------------------------------------------------------------------


def set_rating(skill: str, key: str) -> None:
    if ss[key] is None:
        D()["ratings"].pop(skill, None)
    else:
        D()["ratings"][skill] = ss[key]


def toggle_strength(skill: str, key: str) -> None:
    top = D()["topSkills"]
    if ss[key] and skill not in top and len(top) < MAX_STRENGTHS:
        top.append(skill)
    elif not ss[key] and skill in top:
        top.remove(skill)


def skill_row(skill: str, tag: str, own: Optional[dict] = None) -> None:
    d = D()
    with st.container(border=True):
        name, strength, rating = st.columns([5, 3, 4], vertical_alignment="center")
        name.caption(tag.upper())
        name.markdown(f"**{md(skill)}**{skill_badge(own)}")
        if own:
            key = f"top_{skill}"
            ss[key] = skill in d["topSkills"]
            strength.checkbox(
                ":material/star: Strength",
                key=key,
                disabled=len(d["topSkills"]) >= MAX_STRENGTHS and skill not in d["topSkills"],
                on_change=toggle_strength,
                args=(skill, key),
            )
        key = f"rate_{skill}"
        ss[key] = d["ratings"].get(skill)
        rating.segmented_control(
            f"{skill} rating",
            [0, 1, 2, 3, 4],
            key=key,
            on_change=set_rating,
            args=(skill, key),
            label_visibility="collapsed",
        )


def step_ratings() -> None:
    d = D()
    section_title(
        "Rate your skills",
        "Choose the level that best reflects what you can do today. Nothing is selected by default.",
    )
    with st.container(border=True):
        for column, (level, text) in zip(st.columns(5), enumerate(RATING_LABELS)):
            column.markdown(f"**{level}**  \n:gray[{text}]")
        st.caption(
            "0 none · 1 basic awareness · 2 basic tasks with guidance · 3 works independently · "
            "4 handles complex work and helps others"
        )
    field_error("ratings")
    field_error("topSkills")

    st.markdown("#### Your skills")
    st.caption(
        "Mark up to 3 of your strongest skills with the star. This helps us rank suggestions even "
        "if you rate several skills the same."
    )
    st.caption(f"**{len(d['topSkills'])} of {MAX_STRENGTHS} strengths chosen**")
    if len(d["topSkills"]) >= MAX_STRENGTHS:
        st.caption(":orange[You can choose up to 3 strengths]")
    for skill in d["skills"]:
        skill_row(skill["label"], "Your skill", skill)

    st.markdown("#### AI and role skills")
    details = api.occupation_details(d["occupationId"])
    for skill, tag in api.rating_skill_rows(details, [s["label"] for s in d["skills"]]):
        skill_row(skill, tag)


# ---------------------------------------------------------------------------
# Step 6: interests
# ---------------------------------------------------------------------------


def set_target_occupations(key: str) -> None:
    by_lower = api.load_options()["occupationByLower"]
    targets, seen = [], set()
    for value in ss[key]:
        match = by_lower.get(value.strip().lower())
        occupation = match or value.strip()
        if occupation and occupation.lower() not in seen and len(targets) < MAX_TARGET_OCCUPATIONS:
            seen.add(occupation.lower())
            targets.append({"label": occupation, "custom": match is None})
    D()["targetOccupations"] = targets


def ai_interest_changed() -> None:
    if D()["aiInterest"] == "No":
        D()["aiRoles"] = []
        set_field("aiRoleOther", "")


def toggle_ai_role(role_id: str, key: str) -> None:
    roles = D()["aiRoles"]
    if ss[key] and role_id not in roles and len(roles) < MAX_AI_ROLES:
        roles.append(role_id)
    elif not ss[key] and role_id in roles:
        roles.remove(role_id)


def set_general_interests(key: str) -> None:
    old, new = D()["generalInterests"], ss[key] or []
    if len(new) <= MAX_GENERAL_INTERESTS:
        # Keep the order in which they were picked.
        D()["generalInterests"] = [i for i in old if i in new] + [i for i in new if i not in old]


def step_interests() -> None:
    options = api.load_options()
    d = D()
    section_title(
        "Your interests",
        "Tell us what you'd like to do next. This does not commit you to a role change.",
    )

    chosen = [item["label"] for item in d["targetOccupations"]]
    known = set(options["allOccupations"])
    ss["target_occupations"] = chosen
    st.multiselect(
        "Occupations you’re interested in",
        options["allOccupations"] + [label for label in chosen if label not in known],
        key="target_occupations",
        max_selections=MAX_TARGET_OCCUPATIONS,
        accept_new_options=True,
        placeholder="Search occupations…",
        on_change=set_target_occupations,
        args=("target_occupations",),
    )
    custom = [item["label"] for item in d["targetOccupations"] if item["custom"]]
    st.caption(
        "Choose up to 5 from the list, or type your own if none fits. Or select 'Not sure'."
        + (f" Custom: {md(', '.join(custom))}" if custom else "")
    )

    radio_field(
        "aiFamiliarity",
        label("How familiar are you with how AI is changing roles in your field?", required=True),
        ["Not familiar", "Somewhat familiar", "Very familiar"],
    )
    field_error("aiFamiliarity")
    radio_field(
        "aiInterest",
        label(
            "Are you interested in AI-augmented roles – roles where AI tools support or change the work?",
            required=True,
        ),
        ["Yes", "No"],
        on_change=with_flush(ai_interest_changed),
    )
    field_error("aiInterest")

    if d["aiInterest"] == "Yes":
        st.markdown(label("**Which AI-augmented roles interest you?**", required=True))
        st.caption("Choose up to 3")
        roles = api.AI_ROLES + [{"id": "other", "title": "Other", "description": ""}]
        for start in range(0, len(roles), 2):
            for column, role in zip(st.columns(2), roles[start : start + 2]):
                with column, st.container(border=True):
                    key = f"ai_role_{role['id']}"
                    ss[key] = role["id"] in d["aiRoles"]
                    st.checkbox(
                        f"**{md(role['title'])}**",
                        key=key,
                        disabled=len(d["aiRoles"]) >= MAX_AI_ROLES and role["id"] not in d["aiRoles"],
                        on_change=toggle_ai_role,
                        args=(role["id"], key),
                    )
                    if role["description"]:
                        st.caption(role["description"])
        field_error("aiRoles")
        if "other" in d["aiRoles"]:
            text_field("aiRoleOther", label("Which role?", required=True))
            field_error("aiRoleOther")

    ss["general_interests"] = list(d["generalInterests"])
    st.pills(
        "General interests",
        api.GENERAL_INTERESTS + ["Other"],
        selection_mode="multi",
        key="general_interests",
        on_change=set_general_interests,
        args=("general_interests",),
    )
    st.caption("Optional · Topics you enjoy that aren't already one of your skills. Choose up to 5.")
    if "Other" in d["generalInterests"]:
        text_field("generalInterestOther", "Which interest?")


# ---------------------------------------------------------------------------
# Step 7: review
# ---------------------------------------------------------------------------


def step_review() -> None:
    d = D()
    languages = ", ".join(
        f"{language_name(row)}{' · ' + row['level'] if row['level'] else ''}"
        f"{' (preferred at work)' if row['preferred'] else ''}"
        for row in d["languages"]
    )
    role_titles = {role["id"]: role["title"] for role in api.AI_ROLES}
    ai_roles = [d["aiRoleOther"] if r == "other" else role_titles.get(r, r) for r in d["aiRoles"]]
    interests = [d["generalInterestOther"] if i == "Other" else i for i in d["generalInterests"]]
    task_count = len(d["tasks"])
    cards = [
        (
            "Consent & CV",
            1,
            [
                ("Profile sharing", "HR/L&D allowed" if d["hrView"] else "Private"),
                ("CV", d["cvName"] or "Not provided"),
            ],
        ),
        (
            "Current role",
            2,
            [
                (
                    "Occupation",
                    d["occupationOther"] if d["occupation"] == "Other" else d["occupation"],
                ),
                ("Role", " · ".join(filter(None, [d["jobTitle"], d["seniority"]]))),
                ("Tasks", f"{task_count} task{'' if task_count == 1 else 's'} selected" if task_count else "None selected"),
                ("Experience", f"{d['totalYears']} years total"),
                ("Education", ", ".join(filter(None, [d["qualification"], d["study"]]))),
                ("Languages", languages),
            ],
        ),
        (
            "Skills",
            3,
            [
                ("Skills", ", ".join(skill["label"] for skill in d["skills"])),
                ("Strengths", ", ".join(f"★ {skill}" for skill in d["topSkills"])),
            ],
        ),
        (
            "Interests",
            5,
            [
                ("Occupations of interest", ", ".join(t["label"] for t in d["targetOccupations"]) or "Not sure"),
                ("AI familiarity", d["aiFamiliarity"]),
                ("Interested in AI-augmented roles", d["aiInterest"]),
                ("AI-augmented roles", ", ".join(filter(None, ai_roles)) or "None"),
                ("General interests", ", ".join(filter(None, interests)) or "None"),
            ],
        ),
    ]
    section_title(
        "Review your profile",
        "Check your answers before submitting. You can edit any section now or update your profile later.",
    )
    for start in range(0, len(cards), 2):
        for column, (title, edit_step, rows) in zip(st.columns(2), cards[start : start + 2]):
            with column, st.container(border=True):
                heading, edit = st.columns([3, 1], vertical_alignment="center")
                heading.markdown(f"**{title}**")
                edit.button("Edit", key=f"edit_{title}", type="tertiary", on_click=go_to, args=(edit_step,))
                for row_label, value in rows:
                    st.caption(row_label.upper())
                    st.markdown(md(value) if value.strip() else ":gray[—]")
    st.caption(
        "By submitting, you confirm that this profile is accurate to the best of your knowledge. "
        "Your information will only be used as described in the privacy notice."
    )


# ---------------------------------------------------------------------------
# Page
# ---------------------------------------------------------------------------

RENDER_STEP = [step_consent, step_cv, step_role, step_skills, step_ratings, step_interests, step_review]


def sidebar() -> None:
    with st.sidebar:
        st.markdown("### TaskBridge :gray[IT]")
        st.caption("Career development")
        st.caption(":material/lock: Your profile is private")
        if ss.pf_submitted:
            return
        st.divider()
        st.caption("**EMPLOYEE PROFILE**")
        for index, (title, detail) in enumerate(STEPS):
            if index < ss.pf_step:
                icon = ":material/check_circle:"
            elif index == ss.pf_step:
                icon = ":material/radio_button_checked:"
            else:
                icon = ":material/radio_button_unchecked:"
            st.button(
                f"{index + 1}\\. {title}",  # escaped, or markdown reads "1. Consent" as a list
                key=f"nav_{index}",
                help=detail,
                icon=icon,
                type="primary" if index == ss.pf_step else "tertiary",
                on_click=go_to,
                args=(index,),
                width="stretch",
            )


def thank_you() -> None:
    with st.container(border=True):
        st.markdown("## :green[:material/check_circle:] Profile submitted")
        st.markdown(
            f"Thank you. Profile **{md(ss.pf_saved['profileId'])}** has been saved to **{md(ss.pf_saved['file'])}**."
        )
        if ss.pf_saved.get("submittedDate"):
            st.markdown(
                f":material/schedule: Submitted on **{ss.pf_saved['submittedDate']}** at "
                f"**{ss.pf_saved['submittedTime']}** ({md(ss.pf_saved['timeZone'])})"
            )
        st.button(
            "Continue to your AI assessment",
            icon=":material/arrow_forward:",
            type="primary",
            on_click=navigate,
            args=("AI impact", ss.get("pf_live", False)),
        )
        st.button("Fill in another profile", on_click=start_new_profile)
        st.caption("You can update or delete your information at any time.")


def form() -> None:
    step = ss.pf_step
    st.progress((step + 1) / len(STEPS), text=f"Step {step + 1} of {len(STEPS)} · {STEPS[step][0]}")

    if "save" in ss.pf_errors:
        st.error(md(ss.pf_errors["save"]), icon=":material/cloud_off:")
    elif ss.pf_errors:
        messages = list(dict.fromkeys(ss.pf_errors.values()))
        count = "one field" if len(ss.pf_errors) == 1 else f"{len(ss.pf_errors)} fields"
        st.error(
            f"**Please check {count}**\n\n" + "\n".join(f"- {md(message)}" for message in messages),
            icon=":material/info:",
        )

    with st.container(border=True):
        RENDER_STEP[step]()

    if step == len(STEPS) - 1 and "save" not in ss.pf_errors:
        problem = api.backend_problem()
        if problem:
            st.warning(md(problem), icon=":material/cloud_off:")

    back, _, forward = st.columns([1, 2, 1])
    if step > 0:
        back.button("Back", icon=":material/arrow_back:", on_click=go_to, args=(step - 1,), type="tertiary")
    if step < len(STEPS) - 1:
        forward.button("Continue", icon=":material/arrow_forward:", on_click=next_step, type="primary", width="stretch")
    else:
        forward.button("Submit profile", icon=":material/check:", on_click=submit, type="primary", width="stretch")
    st.caption("Your answers are kept only while this page is open. Don’t refresh before you submit.")


def scroll_to_top() -> None:
    """After a step change, scroll the page back up (Streamlit keeps the scroll position)."""
    components.html(
        f"""<script>/* {uuid.uuid4().hex} */
        const doc = window.parent.document;
        for (const selector of ['[data-testid="stMain"]', '[data-testid="stAppViewContainer"]', 'section.main']) {{
          const element = doc.querySelector(selector);
          if (element) element.scrollTo({{ top: 0, behavior: "smooth" }});
        }}
        window.parent.scrollTo({{ top: 0, behavior: "smooth" }});
        </script>""",
        height=0,
    )


def render_profile(live: bool = False) -> None:
    ss.pf_live = live
    if not db.read_url():
        st.title("Employee profile")
        st.info("The profile form needs the database. Set DATABASE_URL (and PROFILE_DATABASE_URL to save profiles) in the .env file.")
        return
    try:
        api.load_options()
    except Exception as error:
        st.title("Employee profile")
        st.error(f"Could not load occupations and skills from the database ({type(error).__name__}).")
        return
    init_state()
    flush()
    sidebar()
    if ss.pf_submitted:
        thank_you()
    else:
        form()
    if ss.pf_scroll_top:
        ss.pf_scroll_top = False
        scroll_to_top()