# Dashboard 1 — Task Exposure Matrix update

Apply to the existing V3 installation, with or without the earlier OpenAI Donut Update.
Merge the `dashboard1/` and `tests/` directories into the outer local `dashboard1/` directory. Back up any local edits first. Do not remove `.env`, `.venv`, `data.py`, or the original CSV.

## Changes
- Retain the OpenAI donut, E0/E1/E2 labels and explanations in Section 1. ILO keeps its original overview chart and thresholds.
- Section 2 shows one square per linked task (including Unknown) for either source. No top-15 truncation. Hover shows the description, ID, category and score. Clicking a square clears the list filters and selects its task; the existing task selector remains available as a fallback.
- Search and category filters apply to the list only; the matrix always represents all tasks. Selecting a task updates Section 3.
- Remove the standalone Supporting Evidence section from the page. Evidence fields and reviewed-transformation acceptance rules are retained; the original evidence rendering helper remains available but is not called. Renumber Emerging Career Opportunities to Section 4.
- No database writes, changed scores, new requirements or career recommendation changes.

## Windows (PowerShell, outer dashboard1 directory)

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m streamlit run app.py
```

20 automated tests passed against the archived V2 + V3 + donut source files in the development environment. The full browser UI was not tested there because Streamlit was unavailable. Test locally: count squares including Unknown, hover/click a square (check Inspect a task and Section 3), filter/search, switch sources, and confirm the page has four sections.
