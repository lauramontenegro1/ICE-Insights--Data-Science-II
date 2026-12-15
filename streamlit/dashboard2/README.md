# Dashboard 2 — Job Matching (Career Recommendations)

Streamlit pages that recommend occupations to a user based on the **skills they have**, show the **skill gap** for the occupation they choose, and respect an **AI exposure filter** (an occupation more exposed to AI than the user's current one is never recommended).

This README is written for whoever integrates this with **Dashboard 1 (AI Impact)** and with the **user-profile / CV page** and the **learning-plan page**. The most important section is [Integration contract (`st.session_state`)](#integration-contract-stsession_state).

---

## 1. What it does

1. The user's **current occupation** is known (comes from another page).
2. Every other occupation gets a **matching score** (0–1) = cosine similarity between the two occupations' skill vectors.
3. Occupations with an **AI exposure score higher than the current occupation's** are removed.
4. The user picks one of the top recommendations → **Review skills** page shows what they already have and what is missing.
5. The missing skills are saved in `st.session_state` for the **learning-plan page**.

## 2. Run it

```bash
python -m pip install streamlit scikit-learn scipy pandas numpy sqlalchemy "psycopg[binary]"
cd dashboard2
python -m streamlit run main.py
```

Tested with Streamlit 1.68, scikit-learn 1.9, scipy 1.18, pandas 3.0, numpy 2.5, Python 3.12. A recent Streamlit is required (`width="stretch"` is used on buttons).

### Database connection

The app reads one table from Neon (Postgres) through `st.connection("neon", type="sql")`.
Create `.streamlit/secrets.toml` **next to `main.py`** (exact folder and file name):

```toml
[connections.neon]
url = "postgresql://USER:PASSWORD@HOST/DBNAME?sslmode=require"
```

> **Never commit `secrets.toml`.** Add `.streamlit/secrets.toml` to `.gitignore`. If a password was ever pasted in chat/code/Git history, rotate it in the Neon console.

The connection name (`neon`) must match the section name (`[connections.neon]`).

## 3. Project structure

```
dashboard2/
├── main.py                      # entrypoint: registers the pages (st.navigation)
├── current_occupation_TEST.py   # PLACEHOLDER page: user picks current occupation
├── recommended_occ.py           # Page: recommendations (+ AI exposure filter)
├── skills_review.py             # Page: strengths / skill gaps for the chosen occupation
├── common_data.py               # Streamlit side: DB loading, caches, session_state readers
├── dashboard2_jobmatching.py    # Pure logic (no Streamlit): matrix, scores, gaps
└── .streamlit/
    ├── secrets.toml             # NOT in Git
    └── config.toml              # optional (theme)
```

Page file names are used by `st.Page`, `st.switch_page` and `st.page_link`. **If a file is renamed, update all three places** (`main.py`, and every `switch_page` / `page_link` that mentions it), otherwise Streamlit raises `StreamlitPageNotFoundError`.

## 4. Data used

### Table `occupations_skills` (Postgres)

One row per (occupation, skill) pair. The app selects exactly these columns:

| column | meaning |
|---|---|
| `occupation_id` | occupation identifier (**the key used everywhere**, also in `session_state`) |
| `title` | occupation name shown in the UI |
| `skill_id` | skill identifier (**same key used in `user_skills`**) |
| `preferred_label` | skill name shown in the UI |
| `relation_type` | `essential` or `optional` (ESCO relation) |

`relation_type` becomes a weight: `essential → 1.0`, `optional → 0.5` (`WEIGHTS` in `dashboard2_jobmatching.py`).

**Data requirements (check them if results look strange):**
- Only `essential` / `optional` are supported. Any other value becomes `NaN` and breaks the matrix.
- No duplicated (`occupation_id`, `skill_id`) pairs: duplicates are **summed** by the sparse matrix (a duplicated essential skill would weigh 2.0).

```sql
SELECT relation_type, count(*) FROM occupations_skills GROUP BY 1;            -- only essential / optional
SELECT count(*) FROM (SELECT occupation_id, skill_id FROM occupations_skills
                      GROUP BY 1,2 HAVING count(*) > 1) d;                    -- expected: 0
```

## 5. The central idea: indices vs ids

Two kinds of identifiers are used. Mixing them is the most common bug.

| | what it is | example | where |
|---|---|---|---|
| **id** | the value from the database | `occupation_id`, `skill_id` | `st.session_state`, DB |
| **index** | integer position in the matrix (row for occupations, column for skills) | `cur_idx`, `tgt_idx`, `have_idx` | inside the pages and in `dashboard2_jobmatching.py` |

Convert with the lists returned by `load_model()`:

```python
idx = occ_ids.index(occupation_id)   # id  -> row index
occupation_id = occ_ids[idx]         # row index -> id
skill_names[k]                       # column index -> skill name
skill_ids[k]                         # column index -> skill id (from load_skill_ids())
```

`occ_ids`, `occ_titles` are aligned to the **rows** of `M`; `skill_ids`, `skill_names` are aligned to the **columns** of `M`. Both are built from the sorted categories of the same DataFrame, so they always match.

## 6. Integration contract (`st.session_state`)

Pages communicate **only** through `st.session_state`. This is the table to integrate the dashboards.

### Keys READ by this dashboard (other pages must WRITE them)

| key | type | who should write it | meaning | if missing |
|---|---|---|---|---|
| `current_occupation_id` | same type as `occupations_skills.occupation_id` | CV / profile page (today: `current_occupation_TEST.py`) | user's current occupation | `recommended_occ.py` shows "select your occupation" and stops |
| `user_skills` | `list` of `skill_id` | CV / profile page | skills the user has (**same ids** as `occupations_skills.skill_id`; unknown ids are ignored) | **DEMO MODE**: the essential skills of the current occupation are used as the user's skills (a banner says so) |
| `ai_exposure` | `dict {occupation_id: float}` | Dashboard 1 (AI impact) | AI exposure score per occupation; **higher = more exposed** | AI filter is **OFF** and a warning is shown |
| `user_profile` | `dict` with `"name"`, `"headline"` (both optional) | profile page | text in the profile summary card | shows "Your profile" and the current occupation title |
| `target_score` | `float` 0–1 | *(currently nobody)* | matching score of the chosen occupation, shown in the banner of `skills_review.py` | banner shows no "% match" |

Notes:
- `ai_exposure` should contain the score of the **current occupation and of the candidate occupations**. Occupations without a score are kept by default (see `EXCLUDE_UNKNOWN` below). If the current occupation has no score, the filter is turned off.
- `ai_exposure` keys may be numbers or strings; both are matched.
- `target_score` is read by `skills_review.py` but `recommended_occ.py` does not write it right now. To show it, add `st.session_state["target_score"] = scores[selected]` right before `st.switch_page("skills_review.py")`.
- `session_state` lives only while the browser tab/session is open. A page refresh (F5) clears it. Do **not** use `key="current_occupation_id"` on a widget: Streamlit deletes widget keys when their page is not displayed; assign with `st.session_state["..."] = value` instead (inside the button click).

### Keys WRITTEN by this dashboard (other pages may READ them)

| key | type | written by | meaning |
|---|---|---|---|
| `current_occupation_id` | id | `current_occupation_TEST.py` (placeholder) | user's current occupation |
| `target_occupation_id` | id | `recommended_occ.py` (button "Choose occupation and review skills") | occupation the user wants to follow |
| `missing_skill_ids` | `list` of `skill_id` | `skills_review.py` | skills missing for the target occupation (essential first, then optional; ordered by importance) → **input of the learning-plan page** |
| `missing_skills` | `list` of `str` | `skills_review.py` | same list as readable names |

Internal keys (do not use from other pages): `selected_idx` (index of the highlighted recommendation), `_rec_for` (current-occupation index the recommendations were built for).

### Navigation order (`main.py`)

```python
st.navigation([
    st.Page("current_occupation_TEST.py", title="Current Occupation"),
    st.Page("recommended_occ.py",        title="Recommended Occupation"),
    st.Page("skills_review.py",          title="Review Skills"),
])
```

When merging with the other dashboard, add its pages to this list. For the "Dashboard 1 → Dashboard 2" flow, Dashboard 1 must run **before** `recommended_occ.py` so `ai_exposure` is already in `session_state`.

## 7. Variable reference

### `dashboard2_jobmatching.py` (pure logic, no Streamlit)

| name | what it is |
|---|---|
| `WEIGHTS` | `{"essential": 1.0, "optional": 0.5}` |
| `map_weights(df)` | adds column `weight` from `relation_type` |
| `build_matrix(df)` | returns `(M, occ_ids, skill_ids)`; `M` is a **sparse** matrix, **rows = occupations, columns = skills, value = weight** |
| `too_exposed_mask(exposure, current, exclude_unknown=False)` | boolean array: `True` = occupation **cannot** be recommended (score > current's). `None` if the filter cannot be applied |
| `recommend(M, current, top_n, exposure=None, exclude_unknown=False)` | returns `(top_idx, top_scores)`: occupation indices and cosine scores, best first; never contains the current occupation or too-exposed ones |
| `skills_of_occupation(M, idx, min_importance)` | skill indices of an occupation with weight ≥ `min_importance` (**demo only**) |
| `skill_gap(M, tgt_idx, have_idx, min_importance)` | returns `(has, missing)`: lists of `(skill_index, weight_in_target)` ordered by importance |
| `role_match(M, tgt_idx, have_idx)` | 0–1: share of the target occupation's total skill weight the user covers |
| `reason(target_title, has, missing, skill_names, n_show=3)` | one-sentence explanation text |

### `common_data.py` (Streamlit side)

| name | what it is |
|---|---|
| `load_relations()` | `SELECT` from `occupations_skills` + weights; cached 1 h (`st.cache_data`) |
| `load_model()` | returns `M, occ_ids, occ_titles, skill_names`; cached (`st.cache_resource`) |
| `load_skill_ids()` | `skill_ids` aligned to the columns of `M` |
| `get_user_skill_idx(M, cur_idx)` | reads `user_skills`; returns `(have_idx, is_demo)` |
| `get_ai_exposure(occ_ids)` | reads `ai_exposure`; returns a float array aligned to `occ_ids` (`NaN` = no score) or `None` |

### Variables inside the pages

| variable | page | content |
|---|---|---|
| `M` | all | sparse matrix occupations × skills (weights) |
| `occ_ids`, `occ_titles` | all | ids / names of the occupations (rows of `M`) |
| `skill_ids`, `skill_names` | `skills_review.py` (`skill_names` in all) | ids / names of the skills (columns of `M`) |
| `cur_id`, `cur_idx` | recommended, skills | current occupation: id and row index |
| `tgt_id`, `tgt_idx` | skills_review | chosen occupation: id and row index |
| `have_idx` | recommended, skills | **column indices of the user's skills** |
| `is_demo` | recommended, skills | `True` when `user_skills` was not provided |
| `exposure` | recommended | float array (one value per occupation), `None` if the filter is off |
| `top_idx`, `top_scores` | recommended | recommended occupation indices and scores |
| `scores` | recommended | `{occupation_index: score}` |
| `best`, `others`, `selected` | recommended | index of the best recommendation / of the other ones / of the highlighted one |
| `has`, `missing` | recommended | output of `skill_gap` (essential skills only) |
| `has_all`, `missing_all` | skills_review | output of `skill_gap` with essential **and** optional skills |
| `essential_has`, `optional_has`, `essential_missing`, `optional_missing` | skills_review | the lists above split by weight (≥ 1.0 essential, otherwise optional) |
| `match` | skills_review | `role_match` result (0–1) |

### Settings (constants to tune)

| constant | file | default | effect |
|---|---|---|---|
| `MIN_IMPORTANCE` | `recommended_occ.py` | `1.0` | only essential skills of the target count for the reason text |
| `N_OTHERS` | `recommended_occ.py` | `6` | how many other occupations appear next to the best one |
| `EXCLUDE_UNKNOWN` | `recommended_occ.py` | `False` | `True` also blocks occupations that have **no** AI exposure score |
| `MAX_CHIPS` | `skills_review.py` | `40` | skills listed in "Identified skills" before "+N more" |
| `WEIGHTS` | `dashboard2_jobmatching.py` | 1.0 / 0.5 | weight of essential / optional skills |

## 8. How the calculation works

**Matching score.** Each occupation is a row of weights over all skills. The score between the current occupation `A` and a candidate `B` is the cosine similarity `A·B / (|A||B|)` (0 = no skill in common, 1 = same profile).

**AI exposure filter.** With `e` = exposure array and `c` = current occupation:
`blocked = e > e[c]` (strictly greater; equal is allowed). Blocked occupations get score `-1` and are dropped. Unknown scores (`NaN`) are kept unless `EXCLUDE_UNKNOWN = True`. No score for the current occupation, or no scores at all → filter off (with a warning).

**Skill gap.** For the target occupation, take the skills with weight ≥ the chosen threshold, ordered by weight. Those whose index is in `have_idx` are `has`; the others are `missing`.

**Role match.** `sum(weights of target skills the user has) / sum(all target weights)`.

## 9. Known limitations / to-do for the integration

- `current_occupation_TEST.py` is a **placeholder**; replace it with the real page and keep writing `current_occupation_id` (and `user_skills`).
- Demo mode: without `user_skills`, the user's skills are just the essential skills of the current occupation.
- `ai_exposure` is produced by Dashboard 1 and must be keyed by the same `occupation_id` as `occupations_skills`.
- The matrix is rebuilt only when the cache expires (1 h) or the app restarts; changing the table needs a restart or a cache clear (`C` in the app → "Clear cache").
- `reason()` returns a Portuguese sentence when there are no skills to compare (`"Não há skills..."`); the other text is English.
- The matrix is built from `occupations_skills` only; occupations with no rows there cannot be recommended.
