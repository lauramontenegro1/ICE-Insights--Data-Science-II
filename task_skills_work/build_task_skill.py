"""
STEP 2: Task -> skill relationships (CANDIDATES, to be reviewed).

No dataset links O*NET tasks to ESCO skills, so we suggest links by
meaning, with a sentence-embedding model (all-MiniLM-L6-v2):

  1. Turn every task sentence and every skill (label + description)
     into a vector of 384 numbers that represents its meaning.
  2. For each task, compare it ONLY with the skills of the occupation(s)
     the task belongs to (we know these from the two link files).
     This keeps suggestions realistic: a hotel task is never matched
     to a programming skill just because the words look alike.
  3. Keep the TOP_K most similar skills, if their cosine similarity is
     at least MIN_SIMILARITY.
  4. Save every link with validation = 'candidate', plus a random
     sample for a human to check.

Usage:
  python build_task_skill.py <path-to-repo> <path-to-skills_work>

Needs: python -m pip install pandas sentence-transformers
Output: structured_data/task_skills.csv, review_sample.csv
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sentence_transformers import SentenceTransformer

TOP_K = 3              # at most 3 skills per task and occupation
MIN_SIMILARITY = 0.45  # weaker matches are dropped (checked: below ~0.45 mostly wrong)
MODEL = "sentence-transformers/all-MiniLM-L6-v2"

repo = Path(sys.argv[1])
skills_work = Path(sys.argv[2])
here = Path(__file__).parent
out = here / "structured_data"
out.mkdir(exist_ok=True)

# 1. Load ----------------------------------------------------------------
occ_tasks = pd.read_csv(repo / "cleaning_data" / "tasks.csv", dtype=str)
occ_skills = pd.read_csv(out / "occupation_skills.csv", dtype=str)  # from STEP 1
skills = pd.read_csv(skills_work / "skill.csv", dtype=str)

tasks = occ_tasks.drop_duplicates("task_id")[["task_id", "task_description"]]
print("unique tasks:", len(tasks), "| unique skills:", len(skills))

# 2. Embed every task and every skill once ------------------------------
model = SentenceTransformer(MODEL)
skill_text = skills["preferred_label"] + ". " + skills["description"].fillna("")
task_vec = model.encode(tasks["task_description"].tolist(), batch_size=64,
                        normalize_embeddings=True, show_progress_bar=True)
skill_vec = model.encode(skill_text.tolist(), batch_size=64,
                         normalize_embeddings=True, show_progress_bar=True)

task_row = {t: i for i, t in enumerate(tasks["task_id"])}
skill_row = {u: i for i, u in enumerate(skills["source_id"])}

# 3. For each occupation: compare its tasks with its skills -------------
skills_of = occ_skills.groupby("occupation_esco_id")["source_skill_id"].apply(list)
tasks_of = occ_tasks.groupby("occupation_id")["task_id"].apply(lambda s: sorted(set(s)))

links = []
for occ, task_ids in tasks_of.items():
    if occ not in skills_of:
        continue
    cand = skills_of[occ]
    S = skill_vec[[skill_row[u] for u in cand]]          # skills of this occupation
    for t in task_ids:
        sims = S @ task_vec[task_row[t]]                  # cosine similarity
        for j in np.argsort(-sims)[:TOP_K]:
            if sims[j] >= MIN_SIMILARITY:
                links.append((t, cand[j], float(sims[j]), occ))

links = pd.DataFrame(links, columns=["source_task_id", "source_skill_id",
                                     "similarity", "occupation_esco_id"])

# A task can belong to several occupations: keep one row per task-skill
# pair with its best score and the number of occupations that support it.
result = (links.groupby(["source_task_id", "source_skill_id"])
          .agg(similarity=("similarity", "max"),
               supporting_occupations=("occupation_esco_id", "nunique"))
          .reset_index())
result["similarity"] = result["similarity"].round(3)
result["method"] = f"embedding:{MODEL.split('/')[-1]};top{TOP_K};min{MIN_SIMILARITY}"
result["source"] = "TaskBridge"
result["validation"] = "candidate"
result.to_csv(out / "task_skills.csv", index=False)

# 4. Report + review sample ---------------------------------------------
covered = result["source_task_id"].nunique()
print(f"task_skills.csv: {len(result)} links")
print(f"tasks with at least one skill: {covered} of {len(tasks)} "
      f"({covered / len(tasks):.0%})")
print("similarity: min {:.2f}, median {:.2f}, max {:.2f}".format(
    result.similarity.min(), result.similarity.median(), result.similarity.max()))

task_text = dict(zip(tasks["task_id"], tasks["task_description"]))
skill_label = dict(zip(skills["source_id"], skills["preferred_label"]))
sample = result.sample(min(60, len(result)), random_state=1).copy()
sample.insert(1, "task_description", sample["source_task_id"].map(task_text))
sample.insert(3, "skill_label", sample["source_skill_id"].map(skill_label))
sample["is_correct"] = ""   # fill in: yes / no / partly
sample.to_csv(here / "review_sample.csv", index=False)
print("review_sample.csv: 60 random links to check by hand")
