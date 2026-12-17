# TaskBridge IT

One Streamlit app for understanding task exposure and planning skills development. English interface. No login, profile, CV, external job key or database is required for the repository demo.

## What's new in 1.3

Try Career pathways → data analyst → Explore other roles → data scientist. The focused review contains all 63 essential skills and 4 optional skills with candidate task links. Open Other optional skills to inspect the remaining 30. Switch on Include all optional skills to restore the full 97. Save ratings with Update learning plan before changing filters. Previously submitted ratings and progress remain in this session. The first non-empty learning stage opens automatically.

These counts describe occupation requirements in the bundled snapshot. They are not employee skill gaps. Only user-rated skills at levels 0–2 enter the plan. A role with no task evidence retains all skills. The offline review uses the project mapping of O*NET tasks to ESCO occupations, independently of the source occupation picker on AI impact.

## Start

Extract the complete folder first. On Windows with Python 3.13 on PATH, double-click **Start-TaskBridge.cmd**. First setup needs internet access to install dependencies. Keep the console open while presenting. After setup the snapshot works offline. Stop with Ctrl+C.

Manual setup from this directory, using Python 3.11–3.13 in a virtual environment

```sh
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Open the Local URL printed by Streamlit. Both workspaces share one sidebar. Run the tests with `python -m pytest -q`. Do not use a production .env for tests.

## Three-minute walkthrough

1. **AI impact** → choose Data Scientists in the repository snapshot. Review the two measures and open About this assessment. Pick a priority task or click a matrix square. Filter by exposure type and inspect source IDs. Unreviewed transformations remain unavailable.
2. Select **Grow in my role** or **Explore other roles** below the assessment to carry your goal into Career pathways. Confirm your current occupation there. The role shown as a reminder is not an automatic match. Use **Review AI impact** to return. You can also switch pages directly from the sidebar.
3. **Career pathways** → choose data analyst and choose Grow in my role. Review essential and optional requirements. Switch to Explore other roles. Select data scientist and compare the requirements. The ranking compares roles, not an employee against a vacancy.
4. In Skill review set your own ratings in the first column. Use the rating guide. For a course demonstration, data science and statistics have catalogue matches for data scientist. Select Update learning plan. In Learning plan, review the stages, open the course links, change weekly hours, update progress and download a plan. Re-rate the same skills before restoring progress for the same role and source. A progress CSV does not restore ratings.
5. Open Job opportunities. Change the location and use provider links, or search Jooble if configured. Search links need a network connection. No vacancies are fabricated.

## Configuration

Copy .env.example to .env here only if needed. Never commit it. Environment variables take precedence. Restart after changing settings.

| Variable | Use |
|---|---|
| DATABASE_URL | Read-only Neon user in iceinsights, relational tables branch, TLS enabled. Uses read-only transactions. With a URL configured the sidebar starts on Neon. Turn it off in Data & settings to use snapshots. |
| OPENAI_EXPOSURE_CSV | Optional replacement using the same O*NET task IDs and OpenAI Beta scale as cleaning_data/ONET_task_ai_exposure.csv. |
| ENGINE_OUTPUTS_FILE | Optional reviewed JSON. Requires data_kind=real, matching occupation_id, transformations and roles. Only use IDs matching the active source. See dashboard1/analytics.py for evidence checks. |
| ROLE_EXPOSURE_CSV | Optional team-approved occupation scores with occupation_id,ai_exposure,source. Use unique IDs for the active career dataset, one source and comparable values in [0,1]. No automatic crosswalk. |
| COURSE_CATALOGUE_CSV | Optional catalogue with title,provider,url,skills. Bundled catalogue is a historical snapshot. |
| JOOBLE_API_KEY | Optional. Role and location are sent to Jooble only on click. |

See INTEGRATION.md for the source audit, testing and known limitations.
