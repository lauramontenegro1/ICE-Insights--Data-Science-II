# TaskBridge IT integration report · 16 December 2026

Basis: TaskBridge IT Pipeline 1.2 (25 November), available user-flow and meeting notes and the two-workspace decision of 15 December. No separate current flow file was located. Users can develop within their role or explore another without an automatic career-change recommendation.

## Branch audit

The integration branch starts at main a3f14db. All app files are under TaskBridge-IT. Run Streamlit from that folder to load the theme.

| Source | Decision |
|---|---|
| main, feature/employee-profile-form, save-profiles-to-project | Frontend, profile saving and exported options remain separate. No inferred CV or profile transfer. |
| feature/dashboard1 a135f83 | Kept employee view, matrix callbacks, source checks, weighting, read-only SQL and 27 tests. Moved metrics before the chart. Synthetic JSON is a test fixture only. |
| dashboard2-job-matching 729efb7 | Kept sparse cosine, exposure mask and weighted coverage. Replaced three pages and separate credentials with one in-page choice. Seven positive matches precede manual choices. |
| feature/dashboard2 2912f8c | Reused gap, readiness, stages, catalogue, course ranking, duration, progress CSV, vacancy links and 10 tests. Same-role learning is now allowed. Catalogue blob 143a2f4b6d4da92aa4abea907fe24c703144fcb8 has 6,645 parsed records. |
| feature/job-search 58a51b7 | Kept rank_careers and Jooble description/type fields. One German Jooble request on demand with timeout, fallback links and unknown counts preserved. Excluded mock careers and network scripts including the SerpAPI probe. |
| feature/task-table-structuring, pre_processing_data, skills-tables | Upstream imports, validation and skill builders. No ingestion or schema changes. |

## Pipeline and limitations

1. Occupational intelligence. Offline impact uses 229 original O*NET occupations and 4,818 task rows. Offline careers use ESCO occupation_skills and skills snapshots. They use different ID systems. No pooling of distinct O*NET time budgets or automatic crosswalk.
2. Exposure. Pipeline prioritises ILO. Existing OpenAI Beta 0 / 0.5 / 1 and Anthropic estimated shares retained. Divide weighted sum by paired mass. Priority uses score times time share. Missing pairs do not contribute. No observed savings or job loss prediction. ILO is independent, unavailable offline. Microsoft measures are separate and unconnected.
3. Task transformation. Matching real records require accepted status, original statement, title, source URL and transformed text. No generated substitutes.
4. Role evolution. Accepted roles linked to accepted transformations can be inspected on the first page. No verified emerging-role catalogue or demand evidence.
5. Matching. Compare requirements by cosine with essential 1 and optional 0.5. Weighted overlap compares the target with the current role’s essential requirements. Neither is personal fit. Original UI said equal exposure was allowed, code rejects equality. Preserve strict inequality in optional filter. Separate 60/40 experiment disabled without comparable inputs.
6. Learning. Only deliberate 0–4 ratings enter analysis. Original inferred 3/0 defaults bypassed. No vacancy demand is observed, so the demand term contributes nothing and its value is unavailable. Whole-phrase matching offline because keys differ from Neon. 25 skill links lack a matched type. Course leads from the 2024 Coursera snapshot (azrai99/coursera-course-dataset, Apache-2.0 per upstream). Session or CSV progress only.

## Verification and release

- Python 3.13.3, Streamlit 1.68.0 and cached dependencies. Baselines 27 + 10 passed. Integrated suite 44 passed including seven new tests. AppTest covered switching, role selection, filters, priority buttons, chart construction, partial rating state, matched courses, weekly hours, CSV download control, unavailable DB and mocked job timeout. Independent arithmetic and dense-vector checks cover indices and cosine. Ratings injected for plan tests.
- Neon connector SELECTs on relational tables found 426 occupations, 8,542 task links and 18,188 skill links (9,072 essential). At the original check no public task_skills table existed. See 1.3 for the later import. Neon data scientist returned 15 tasks with weights, no ILO scores. Analytics yielded 0.600 average and 0.766 weighted. Offline Data Scientists 15-2051.00 has 16 tasks and yields 0.750 and 0.732. Investigate crosswalks before comparison.
- Browser review at 1280 × 720 on the original release confirmed task matrix selection, exposure cards, page switching, ranking, manual skill input, learning plan, matched course and job search fallback. The follow-up fixes short course duration rounding, link placement and singular labels. Changes checked by automated tests only. CSV round trip, live psycopg and Jooble remain unverified.
- Research decisions: ILO versus Beta, time-share provenance, mapping, strict versus inclusive filter, relevance of 60/40, missing skill types, vetted role evidence and future demand source.

## 1.2 · Guided navigation and employee summary

- Both workspaces open with an employee question and a short explanation of what to do. Sidebar cards describe each workspace. The tip follows the active page and data settings are grouped.
- The task summary precedes the indices. It distinguishes direct and tool-assisted exposure, uses only scored tasks in the denominator, explains time estimates and highlights the highest positive contribution among available pairs. This is a practice suggestion. No validated transformation or personal time saving is implied. Offline O*NET source occupations can differ from Neon mappings.
- The two next-step buttons transfer the development goal. The prior occupation appears as a reminder. Users confirm their career occupation because the identifiers and lists may differ. The return link restores the impact selection. The sidebar still provides independent access.
- 48 tests including both goal transitions and missing/partial coverage. Browser access to the isolated preview timed out. Visual checks listed above apply to the original release.

## 1.3 · Focused skill review and learning stages

Repository audit on 16 December 2026 (Berlin). Main a3f14db and Laura's matching branch 729efb7 were unchanged. This package builds on 1.2. It contains no migration or credentials.

- [feature/dashboard2 · f294cd9](https://github.com/lauramontenegro1/ICE-Insights--Data-Science-II/commit/f294cd9a7c6443fa71c2a7895c405b7e74c015f2) at 22:52. Reused the updated analytics, course module and 11 upstream tests. Adapted the page changes to the existing review, learning and jobs tabs. The first available stage opens automatically. All essential requirements stay in the review. Unrated skills never receive inferred scores. Focus is applied to the review as well as the plan to shorten the initial list. Task availability is checked against the whole role so a partial assessment cannot be mistaken for missing role coverage. Saved ratings outside the current view are retained. The overview, courses, progress and CSV use the selected scope.
- [feature/task-skills · 0c5fe03](https://github.com/lauramontenegro1/ICE-Insights--Data-Science-II/commit/0c5fe03fa6169b6c94f7ebf2f55a5f07007e4a38) at 23:12. The upstream builder uses all-MiniLM-L6-v2, top three per task and occupation, minimum cosine 0.45. No model was retrained. The relational tables branch now has 20,746 task–skill pairs, all marked candidate. They are suggestions, not verified evidence or recommendations to switch careers. The existing read-only live adapter excludes rejected links. The fallback keeps all optional skills when no usable links are available.
- Snapshot lineage. Join task_skills_work/structured_data/task_skills.csv (Git blob b99a33b37b821b98f93f5c6fda42f9a7719298ab) to skills-tables/skills_work/skill.csv (blob 7d2132551009bdf486909b57b4eca281e345f152) on ESCO source URI. Resolve the bundled occupation_skills keys by exact preferred label. Intersect with 8,542 occupation-to-source-task ID pairs read from Neon and the matching role's skill requirements. Save only IDs, similarity and status in data/task_links.csv. Task descriptions in data/linked_tasks.csv come from structured_data/tasks.csv at a135f83. No user or profile records are included.
- Verification. All 18,570 occupation/task/skill triples across 393 occupations matched an independent Neon SELECT by count and sorted ID checksum e1f00733f3841cd88913bd27ade6d6f9. The 33 other occupations keep all optional requirements. No SQL writes. Tests passed for the 1.3 source including role coverage, switching scope and restoring ratings. Browser rendering of this release, live app credentials, real external searches and CSV round trips remain manual checks.
