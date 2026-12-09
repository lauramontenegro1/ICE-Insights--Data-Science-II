# Dashboard 1 — V3 update (dual-source exposure)

Apply the contents of this patch to the existing outer `dashboard1/` directory (the one containing `app.py`). Keep the existing `.env`, `.venv`, `.streamlit/`, `dashboard1/data.py`, `dashboard1/analytics.py`, other tests, and all repository data. The patch contains no credentials and no database migrations. Back up your modified files before replacing them.

## Run (Windows PowerShell, from the existing outer dashboard1 directory)

```powershell
Test-Path ..\cleaning_data\ONET_task_ai_exposure.csv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m streamlit run app.py
```

The first command should return `True`. If not, obtain the team's current cleaned CSV at the repository path, or set `OPENAI_EXPOSURE_CSV` in your local `.env` to the approved absolute path. Required CSV columns: `task_id` (O*NET source ID as text) and `openai_exposure_score` (0, 0.5, 1 or missing). No duplicate conflicting scores are accepted.

## Data and methodology

- Occupations, occupation-task mappings and ILO scores are read dynamically from the existing `relational tables` Neon branch, using the original read-only query.
- OpenAI is read from the existing repository CSV `cleaning_data/ONET_task_ai_exposure.csv`, joined via `tasks.source_task_id = CSV.task_id` only for `tasks.source = 'O*NET'`. No API call or additional model inference. This is not a new Neon table. When a team-approved OpenAI table becomes available, change the adapter in `dashboard1/exposure_sources.py` rather than the UI. Never silently change score encoding.
- Each source has separate raw scores, mean, coverage, task categories, task chart and evidence. The source selector replaces the public Demo/Neon control. Test fixtures from V2 may remain in the package, but the live app never reads them.
- ILO display bands: Low [0,.4), Moderate [.4,.6), High [.6,1]. These are provisional TaskBridge task-level bands, not official ILO occupational grades. OpenAI display labels: 0 Low, .5 Moderate, 1 High (team must confirm original annotation encoding). Never infer job loss, combine scores, impute one source from another, or apply the ILO recommendation filter to OpenAI.
- Coverage = scored / total linked tasks. Mean = unweighted mean of valid scores. Unknown is never counted as zero. The compare-source panel uses the same denominator. ILO score availability does not establish mapping review status.
- On every Streamlit rerun or Refresh data, Neon and the local CSV are read again; statistics and plots are rebuilt. A newer GitHub CSV must first be synchronized to the local repository. No polling, no background refresh.
- Missing real Engine 3/4/5 output remains unavailable, not fabricated. Both source views share the same transformation and career evidence. No new role ranking is implemented here.

## Validation reference (read-only checks on 2026-12-08)

For current `web developer` (OCC_000229 at time of verification): 17 linked tasks; ILO 3 scored, coverage 17.6%, mean .570, Moderate 3, Unknown 14; OpenAI 17 scored, coverage 100%, mean .941176..., High 15, Moderate 2. Values may change as upstream data changes. Global distinct task ID coverage observed from the current Neon tasks and GitHub main CSV: 4714/4735. These are not hard-coded into the dashboard.

## Files changed

- `app.py`: live-only entry point
- `dashboard1/exposure_sources.py`: new source-specific read, join, classification
- `dashboard1/page.py`: source selector, dynamic reads, shared context
- `dashboard1/components.py`: metrics, distribution, source coverage, evidence
- `dashboard1/charts.py`: source-specific score axis
- `requirements.txt`: minimum Streamlit version supports width='stretch'
- `tests/test_exposure_sources.py`: new tests for separate scores, CSV refresh, duplicates and missing data

13 automated tests passed against the V2 project plus this patch in the build environment. Python syntax checked. Live Streamlit browser and psycopg end-to-end execution must still be verified on your workstation; the build environment lacked those libraries. All database inspection was read-only.
