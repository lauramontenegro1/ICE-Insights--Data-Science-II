# TaskBridge IT — Dashboard 1

Employee-facing Streamlit starter: AI Impact & Occupational Transformation. The current dashboard numbering supersedes the older Pipeline 1.2 numbering. This is a standalone development preview, not a production employee application.

## 1. Windows / VS Code

Open this extracted folder in VS Code. Open Terminal > New Terminal (PowerShell). Run:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

If Python 3.11 is not installed but you have another supported Python 3.10+ version, use `py -3 -m venv .venv`. Browser should open at http://localhost:8501. Demo mode is the default and does not need database credentials. Stop the app with Ctrl+C. Run tests with ` .\.venv\Scripts\python.exe -m pytest -q` (omit the leading space). Test the local page in your browser before sharing.

## 2. Live Neon data (read only)

The actual Neon project `task bridge it` was inspected on the `relational tables` branch. The `production` default branch returned no public tables. Ask the team to confirm the intended branch and grant a least-privilege read-only database role. Do not copy credentials into chat or GitHub. From the project folder:

```powershell
Copy-Item .env.example .env
```

Edit `.env` locally and replace the example `DATABASE_URL` with the correct connection string from Neon Connect. Retain the TLS settings (e.g. `sslmode=require`). Use the team's existing configuration instead when integrating. Restart Streamlit and select **Neon (read only)** in the sidebar. Select an occupation; titles may repeat, so the selector includes the actual occupation ID. No tables are created or changed by the app. No employee CV is requested or stored.

Verified tables: `occupations`, `tasks`, `occupations_task`, `ilo_exposure`, `occupations_skills`, `skills`, `skill_labels`. See `dashboard1/data.py` for the tested join keys; use `inspect_schema.sql` for further checks. Data observed at inspection: 852 occupations, 4,735 tasks, 16,724 occupation-task links, 4,735 exposure records but only 134 non-null scores. Web Developer `OCC_000755`: 35 tasks, 7 scored, mean 0.530. Data can change. Coverage is score availability, not confirmed mapping accuracy. The `ilo_exposure` table does not expose a mapping review status or original ILO record ID. Do not infer accepted mappings from similarity alone.

## 3. Five sections and implementation

- Current occupational AI exposure: unweighted mean of valid non-null scores, coverage, task count, unknown count. Default live mode does not classify into Low/Moderate/High; optional preview bands are not official ILO grades. No scores are imputed.
- Task-level AI exposure: table, category filter, chart of up to 15 highest scored visible tasks, task selection.
- Original vs transformed tasks: link accepted Engine 3 records to the selected original `task_id`. Missing records are unknown, not proof of no change. Demo examples are marked illustrative.
- Supporting evidence: ILO mapping description and semantic similarity are separate from accepted transformation evidence. Preserve source, date, original statement and review status.
- Emerging careers: Engine 4/5 output linked to accepted transformations. No fabricated opportunities in live mode. Shows potential pathways, not a personalised ranking unless Engine 5 supplies one. A button stores the selected role for Dashboard 2; it does not yet navigate or compute skills/course recommendations.

## 4. Engine integration

The current inspected branch has no dedicated transformation or emerging role tables. Obtain the actual schema/output functions from the responsible teammates. In the interim a local JSON adapter accepts one occupation per file. See `dashboard1/demo_engine_outputs.json` for the proposed field structure, not real data. Real records should use `data_kind: "real"`, real `occupation_id`, real `task_id` and `role_id`, actual source links and original statements, and a review status of `Accepted` only after human review. Live mode never loads demo records. `ENGINE_OUTPUTS_FILE` may point to a team-approved file; adapt `get_engine_outputs()` to the team's actual database or backend once defined. Do not just relabel the example file as real.

A live transformation needs `transformation_id`, `task_id`, `transformed_task`, `transformation_type`, `review_status`, `source_title`, `source_url`, `source_date`, `original_statement`, `evidence_status`. A live role needs `role_id`, `title`, `role_type`, `description`, `review_status`, `transformation_ids`, `required_skills` (list of strings). The proposed contract is not an assertion that these columns already exist. Internal sources without public URLs may need a different agreed source-reference scheme; adjust the validation function with the team.

For integration, the team app can call `render_dashboard1(mode='Neon (read only)', occupation_id=profile['current_occupation_id'])` from `dashboard1.page`. Profile must come from the team's authenticated employee flow, not an arbitrary untrusted user ID. `st.session_state['selected_target_role_id']` and `selected_target_data_kind` are proposed keys for handing the selected pathway to Dashboard 2. Agree on those keys, validate roles server-side and clear state when the employee logs out or changes. Do not deploy the standalone explorer with production employee records; authentication, authorization, privacy, and secure deployment are separate integration requirements.

## 5. Figma-ready structure and data refresh (v2)

The five dashboard sections are now separate UI functions. The existing read-only SQL, analytics and engine adapter are preserved. Change section order in `dashboard1/page.py`, layout and labels in `dashboard1/components.py`, chart type and size in `dashboard1/charts.py`, shared chart colours in `dashboard1/styles.py`, and native Streamlit colours/font in `.streamlit/config.toml`. These are starter design tokens, not approved Figma specs. Theme and chart palettes should be coordinated with Dashboard 2. Streamlit cannot automatically import arbitrary Figma layouts; advanced custom designs may still require custom components. No custom CSS targeting Streamlit internals is used.

**Data refresh:** In live mode the Refresh data button, ordinary Streamlit interactions, or page reload trigger a fresh, uncached SQL read and recalculation. A UTC query timestamp indicates when occupational data was retrieved. Updates must be committed to the connected database branch first. There is no timer, push subscription, or background refresh when the page is idle. No schema writes are performed. The new test simulates an upstream score update and verifies recalculated coverage and mean.

**Separate exposure sources:** As reported in the team chat, ILO currently has 134 of 4,735 tasks with scores (2.83%); the cleaned OpenAI mapping reportedly covers 4,714 of 4,735 tasks (99.56%). OpenAI is not yet connected in this starter. Once the actual data contract and scoring methodology are confirmed, add a separate OpenAI adapter in `data.py`, independent statistics in `analytics.py`, and source-specific UI in `components.py`/`charts.py`. Do not fill missing ILO values with OpenAI scores, combine the scales, or interpret OpenAI scores as ILO Low ratings. Do not hard-code the reported coverage in production; calculate per-occupation coverage from actual records. Missing scores remain Unknown.

## 6. Code map

- `app.py`: standalone entry point, source selector.
- `dashboard1/data.py`: read-only SQL, demo adapter and future Engine output adapter.
- `dashboard1/analytics.py`: testable calculations and validation.
- `dashboard1/page.py`: page orchestration, live data refresh, and component order.
- `dashboard1/components.py`: five independent Streamlit UI sections.
- `dashboard1/charts.py`: Plotly chart builders.
- `dashboard1/styles.py`: shared visual tokens for charts.
- `.streamlit/config.toml`: global native theme for this standalone app (coordinate with team before replacing any existing config).
- `dashboard1/demo_engine_outputs.json`: clearly fictional examples.
- `tests/test_analytics.py`: tests for coverage, missing values, duplicates, category counts, review and demo/live separation.
- `inspect_schema.sql`: SQL to verify the schema and example metrics.

## 7. Verification and limitations

Python compilation, analytics tests (including simulated refresh), and chart tests were run in the authoring environment. The actual Neon SQL join and aggregate were checked through the database connector, without writes. Streamlit and psycopg were not installed in the authoring runtime, so the complete browser application and local driver connection have not been executed here. Install requirements and run the local demo first. The five UI sections are implemented; live sections 3–5 depend on real Engine outputs. Thresholds, mapping review status, employee profile contract and Dashboard 2 integration must be agreed. The current prototype is not a job-loss prediction model, HR scoring tool or finished production system.
