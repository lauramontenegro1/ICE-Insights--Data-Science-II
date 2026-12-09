# Dashboard 1 — two-section employee view

Cumulative patch for the V2/V3 starter. Copy the contents to the outer `dashboard1` directory (the directory with app.py and .env), merging folders and replacing same-name files. Back up your local work first. Do not remove .env, .venv, or the repository's cleaning_data directory.

## Run (Windows PowerShell)

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m streamlit run app.py
```

The patch contains all prior task-matrix update files needed on top of V3, plus new modules. The existing app.py, data.py, analytics.py and config remain unchanged. ILO is complementary in the assessment and task details, not a separate primary view. OpenAI scores use the existing CSV (no API calls). Anthropic time shares are fetched with a separate read-only query on occupation_id and joined on both occupation_id and task_id; failure leaves the weights unknown. No database changes. Career opportunity UI is removed; existing engine adapter is preserved. No synthetic transformations are shown. Reviewed real transformations can be loaded via the existing ENGINE_OUTPUTS_FILE configuration and must pass existing evidence checks. Optional responsibility/skill fields are displayed only if present. No automatic task transformation generation.

Weighting: sum of score * time share / sum of time share over valid paired tasks. The paired time mass and coverage are shown in assessment details, with a visible caution for incomplete coverage. Priority is raw exposure contribution, not job-loss risk. Zero and unknown remain distinct.

Expected previously verified Web Developer values: 17 tasks, 15 direct, 2 tool-assisted, mean 0.941, weighted 0.981, ILO mean 0.570 from 3 tasks. Results may change as Neon or the local CSV updates.

Tests: 27 passed in the preparation environment. Streamlit and live database connection are not installed/configured in that environment, so browser event and end-to-end live database testing must be performed locally. No new dependencies compared with V3.
