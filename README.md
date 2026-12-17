# ICE-Insights--Data-Science-II
Project for Data Science II of WiSe 26/27 made by ICE Insights regarding Job skills analysis

## Employee profile form (Streamlit) and profile API (FastAPI)

The form in `frontend/` collects employee profiles and sends them to the profile API in `backend/`, which stores them. Start both, each in its own terminal:

```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --reload          # API on http://127.0.0.1:8000, docs on /docs
```

```bash
cd frontend
pip install -r requirements.txt
streamlit run app.py               # form on http://localhost:8501
```

Run the form from inside `frontend/` so Streamlit picks up `frontend/.streamlit/config.toml` (theme, 5 MB CV limit).
The occupation, skill and task lists in `frontend/data/` are generated from `cleaning_data/` by `python export_frontend_data.py`.

### API endpoints

| Method | Path | What it does |
|---|---|---|
| `GET` | `/api/health` | `{"status": "ok"}` when the API is up |
| `POST` | `/api/profiles` | Saves a submitted profile. The API assigns the next free ID (CV01, CV02, …) and the submission time, and returns the timestamp record (201) |
| `GET` | `/api/profiles` | Timestamp record of every submission, oldest first |
| `GET` | `/api/profiles/{profileId}` | One saved profile (404 if there is none) |

A timestamp record looks like this; `submittedAt` is the exact time in UTC, the date and time are in the API computer's time zone:

```json
{"profileId": "CV01", "submittedAt": "2026-12-17T13:47:07.829Z", "submittedDate": "2026-12-17",
 "submittedTime": "19:17:07", "timeZone": "UTC+05:30", "file": "datasets/profiles/profile_CV01.json"}
```

Profiles are saved as `datasets/profiles/profile_<ID>.json` (with `submittedAt`), and `datasets/profiles/submissions.csv` lists every submission with its date and time, rebuilt on each submit. `python list_submissions.py` prints that list and rebuilds the CSV without the API running.

Settings (environment variables):

| Variable | Used by | Default |
|---|---|---|
| `PROFILE_API_URL` | form | `http://127.0.0.1:8000` |
| `PROFILE_API_KEY` | API and form | not set. When set, the `/api/profiles` endpoints need an `X-API-Key` header with this value, and the form sends it |
| `PROFILES_DIR` | API | `datasets/profiles` |

Tests: `cd backend && python -m pytest tests`.
