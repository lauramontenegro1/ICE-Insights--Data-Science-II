"""
Build the TaskBridge skills tables from the team's cleaned data.

Input  (read only, from the team repo):
  cleaning_data/skills.csv          -> which skills are in scope (the team's IT + business selection)
  datasets/raw ESCO/skills_en.csv   -> ESCO URI, description and alternative labels for each skill

Output (written to this folder, NOT into the repo):
  skill.csv        one row per skill
  skill_label.csv  one row per label (preferred + alternative) of each skill
  ai_related_check.csv  skills flagged as AI-related, for a human to check

Usage:
  python build_skill_tables.py <path-to-repo>
"""
import sys
from pathlib import Path

import pandas as pd

repo = Path(sys.argv[1])
out = Path(__file__).parent

# ---------------------------------------------------------------- 1. load
in_scope = pd.read_csv(repo / "cleaning_data" / "skills.csv")
esco = pd.read_csv(repo / "datasets" / "raw ESCO" / "skills_en.csv")

# The raw ESCO file repeats a few rows exactly (e.g. "SQL" appears twice
# with the same URI). Keep one row per URI.
esco = esco.drop_duplicates(subset="conceptUri")

# ------------------------------------- 2. find each in-scope skill in ESCO
# The cleaned table kept only the label, not the ESCO URI, so we join on
# the label. Checked: every ESCO preferred label belongs to exactly one URI,
# so this join is safe.
# The team's cleaning changed some characters (removed commas, straightened
# quotes, ...). The cleaned table already holds the team's match key in
# skill_label_key, so we build the SAME key for the raw ESCO labels, using a
# copy of the team's rules from text_standardization.py (clean_text and
# match_key), and join on it.
import re
import unicodedata

_INVISIBLE = re.compile(r"[​‌‍⁠﻿­]")
_DASHES = re.compile(r"[‐‑‒–—−]")
_QUOTES_S = re.compile(r"[‘’‚´`]")
_QUOTES_D = re.compile(r"[“”„]")


def clean_text(s: pd.Series) -> pd.Series:
    """Team rule: keep capitals, accents and punctuation, but no commas."""
    s = s.astype("string").map(lambda x: unicodedata.normalize("NFKC", x)
                               if pd.notna(x) else x).astype("string")
    s = s.str.replace(_INVISIBLE, "", regex=True)
    s = s.str.replace(_DASHES, "-", regex=True)
    s = s.str.replace(_QUOTES_S, "'", regex=True).str.replace(_QUOTES_D, '"', regex=True)
    s = s.str.replace(",", "", regex=False)
    return s.str.replace(r"\s+", " ", regex=True).str.strip()


def _strip_accents(x):
    if pd.isna(x):
        return x
    return "".join(c for c in unicodedata.normalize("NFKD", x)
                   if not unicodedata.combining(c))


def match_key(s: pd.Series) -> pd.Series:
    """Team rule: lowercase, no accents, keeps + # . - / (so C, C#, C++ differ)."""
    s = clean_text(s).str.casefold()
    s = s.map(_strip_accents).astype("string")
    s = s.str.replace(r"[^\w\s+#.\-/]", " ", regex=True)
    s = s.str.replace(r"\.+$", "", regex=True)
    return s.str.replace(r"\s+", " ", regex=True).str.strip()


in_scope["key"] = in_scope["skill_label_key"]
esco["key"] = match_key(esco["preferredLabel"])
assert not esco["key"].duplicated().any(), "two ESCO skills share a match key"
skills = in_scope[["skill_label", "key"]].merge(
    esco[["key", "conceptUri", "preferredLabel", "description", "skillType",
          "reuseLevel", "altLabels"]],
    on="key", how="left",
)
not_found = skills["conceptUri"].isna().sum()
print(f"in-scope skills: {len(skills)}, not found in ESCO: {not_found}")

# --------------------------------------------- 3. flag AI-related skills
# Simple keyword rule on label + description. It is only a first guess:
# every flagged skill goes into ai_related_check.csv for a human to review.
ai_keywords = [
    "artificial intelligence", "machine learning", "deep learning",
    "neural network", "natural language processing", "computer vision",
    "large language model", "generative ai", "chatbot", "ai ",
]
text = (skills["preferredLabel"].fillna("") + " " +
        skills["description"].fillna("")).str.lower()
skills["is_ai_related"] = text.apply(lambda t: any(k in t for k in ai_keywords))

# ----------------------------------------- 4. stable TaskBridge skill IDs
# Sort by ESCO URI before numbering, so the same skill gets the same ID
# every time the script is run on the same data.
skills = skills.sort_values("conceptUri").reset_index(drop=True)
skills["skill_id"] = [f"SKILL_{i + 1:06d}" for i in range(len(skills))]

# ------------------------------------------------ 5. the skill table
skill_table = pd.DataFrame({
    "skill_id": skills["skill_id"],
    # same text cleaning as the team's other tables (no commas, straight quotes)
    "preferred_label": clean_text(skills["preferredLabel"]),
    "description": clean_text(skills["description"]),
    "skill_type": skills["skillType"],
    "reuse_level": skills["reuseLevel"],
    "is_ai_related": skills["is_ai_related"],
    "source": "ESCO",
    "source_id": skills["conceptUri"],
    "source_version": "1.2.1",  # same as Laura's occupations table
    "validation_status": "imported",
})
skill_table.to_csv(out / "skill.csv", index=False)

# ---------------------------------------------- 6. the skill_label table
# ESCO stores alternative labels in one cell, separated by line breaks.
rows = []
for _, s in skills.iterrows():
    rows.append((s["skill_id"], s["preferredLabel"], "preferred"))
    if isinstance(s["altLabels"], str):
        for alt in s["altLabels"].split("\n"):
            alt = alt.strip()
            if alt and alt != s["preferredLabel"]:
                rows.append((s["skill_id"], alt, "alternative"))

labels = pd.DataFrame(rows, columns=["skill_id", "label", "label_type"])
labels["label"] = clean_text(labels["label"])
labels = labels.drop_duplicates(subset=["skill_id", "label"])
labels.insert(0, "label_id", range(1, len(labels) + 1))
labels["language"] = "en"
labels.to_csv(out / "skill_label.csv", index=False)

# ---------------------------------------- 7. checks to report to the team
skill_table[skill_table["is_ai_related"]][
    ["skill_id", "preferred_label", "description"]
].to_csv(out / "ai_related_check.csv", index=False)

print(f"skill.csv:       {len(skill_table)} rows")
print(f"skill_label.csv: {len(labels)} rows "
      f"({(labels.label_type == 'alternative').sum()} alternative labels)")
print(f"AI-related (to check): {skill_table['is_ai_related'].sum()}")
print("skills with no skill_type / reuse_level:",
      skill_table["skill_type"].isna().sum(), "/",
      skill_table["reuse_level"].isna().sum())
print("skill_id unique:", skill_table["skill_id"].is_unique,
      "| source_id unique:", skill_table["source_id"].is_unique)
