"""
Map each course's Coursera skill tags to ESCO skills (done once, offline).

Coursera tags are short ("Data Warehousing", "Cloud Databases"); ESCO skills
are phrased differently ("implement data warehousing techniques"). Exact
name matching finds too few, so each tag is compared by meaning with every
name of every TaskBridge skill (preferred + alternative labels), using the
same embedding model as the task-skill links (all-MiniLM-L6-v2).

A tag is mapped to its most similar ESCO skill if cosine similarity >= 0.80.
Threshold chosen by inspecting samples: >= 0.80 mostly correct
("Firewall (Computing)" -> "implement a firewall"); 0.75-0.80 mixed
("Big Data Products" -> "statistics", wrong); below mostly wrong.

The result is written into the catalogue as a column esco_skill_ids
(semicolon-separated SKILL_ IDs), so the dashboard needs no model at runtime.

Usage:
  python tools/map_course_skills.py <skill_label.csv from skills_work>
Needs: pip install sentence-transformers
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sentence_transformers import SentenceTransformer

MIN_SIMILARITY = 0.80
MODEL = "sentence-transformers/all-MiniLM-L6-v2"

catalogue_file = Path(__file__).resolve().parent.parent / "data" / "coursera_courses.csv"
labels = pd.read_csv(sys.argv[1])[["skill_id", "label"]].dropna().drop_duplicates()
catalogue = pd.read_csv(catalogue_file)

# 1. All distinct Coursera tags
course_tags = catalogue["skills"].fillna("").map(
    lambda s: [t.strip() for t in s.split(";") if t.strip()])
tags = sorted({t for ts in course_tags for t in ts})
print("distinct course tags:", len(tags), "| ESCO names:", len(labels))

# 2. Embed tags and ESCO names, find the closest name for each tag
model = SentenceTransformer(MODEL)
tag_vec = model.encode([t.lower() for t in tags], batch_size=256,
                       normalize_embeddings=True, show_progress_bar=True)
name_vec = model.encode(labels["label"].str.lower().tolist(), batch_size=256,
                        normalize_embeddings=True, show_progress_bar=True)
best_sim, best_idx = np.zeros(len(tags)), np.zeros(len(tags), dtype=int)
for i in range(0, len(tags), 2000):
    sims = tag_vec[i:i + 2000] @ name_vec.T
    best_idx[i:i + 2000] = sims.argmax(axis=1)
    best_sim[i:i + 2000] = sims.max(axis=1)

tag_to_skill = {t: labels["skill_id"].iat[j]
                for t, j, s in zip(tags, best_idx, best_sim) if s >= MIN_SIMILARITY}
print(f"tags mapped (similarity >= {MIN_SIMILARITY}):", len(tag_to_skill))

# 3. Write the ESCO skill IDs of each course into the catalogue
catalogue["esco_skill_ids"] = course_tags.map(
    lambda ts: ";".join(dict.fromkeys(tag_to_skill[t] for t in ts if t in tag_to_skill)))
catalogue.to_csv(catalogue_file, index=False)
print("courses with at least one ESCO skill:",
      (catalogue["esco_skill_ids"] != "").sum(), "of", len(catalogue))
