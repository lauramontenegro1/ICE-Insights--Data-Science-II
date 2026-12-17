"""Skill-gap and learning-path calculations (pure pandas, easy to test).

Rating scale (team's behaviourally anchored 0-4 scale):
  0 no knowledge · 1 some knowledge · 2 basic tasks with guidance
  3 works independently · 4 complex tasks and supports others

What a rating means for training (team's Engine 6 table):
  0-1 -> New skill (high priority) · 2 -> Develop further
  3   -> Mostly covered (optional refresh) · 4 -> Already strong (no training)
"""
import pandas as pd

RATING_LABELS = {
    0: "0 · No knowledge",
    1: "1 · Some knowledge",
    2: "2 · Basic tasks with guidance",
    3: "3 · Works independently",
    4: "4 · Complex tasks, supports others",
}

STAGES = {
    1: "Stage 1 · Essential foundations",
    2: "Stage 2 · Essential practice",
    3: "Stage 3 · Optional extensions",
}

PROGRESS_STATES = ["Not started", "In progress", "Completed"]


def status_for(rating):
    if rating <= 1:
        return "New skill"
    if rating == 2:
        return "Develop further"
    if rating == 3:
        return "Mostly covered"
    return "Already strong"


def default_ratings(target_skills, current_skill_ids):
    """Starting guess until the employee profile provides real ratings:
    skills the current occupation also needs -> 3, all others -> 0.
    The employee corrects these in the dashboard."""
    current = set(current_skill_ids)
    return {s: (3 if s in current else 0) for s in target_skills["skill_id"]}


def skill_gap(target_skills, ratings, demand=None):
    """Compare the target occupation's skills with the employee's ratings.

    priority = (3 x essential + 1 x optional + 2 x demand) x (4 - rating) / 4

      essential / optional : 1 or 0, from ESCO
      demand               : share of job ads for the target role that mention
                             the skill (0-1); 0 while no job-ad data is connected
      (4 - rating) / 4     : size of the gap; 1 = no knowledge, 0 = already strong
    """
    demand = demand or {}
    gap = target_skills.copy()
    gap["rating"] = gap["skill_id"].map(ratings).fillna(0).astype(int).clip(0, 4)
    gap["status"] = gap["rating"].map(status_for)
    gap["essential"] = (gap["relation_type"] == "essential").astype(int)
    gap["optional"] = (gap["relation_type"] == "optional").astype(int)
    gap["demand"] = gap["skill_id"].map(demand).fillna(0.0)
    gap["gap_factor"] = (4 - gap["rating"]) / 4
    gap["priority"] = ((3 * gap["essential"] + gap["optional"] + 2 * gap["demand"])
                       * gap["gap_factor"]).round(2)
    return gap.sort_values(["priority", "skill"], ascending=[False, True]) \
              .reset_index(drop=True)


def readiness(gap):
    """Share of the target role's skills the employee already covers (rating >= 3)."""
    def share(rows):
        return None if rows.empty else float((rows["rating"] >= 3).mean())
    return {
        "essential": share(gap[gap["essential"] == 1]),
        "all": share(gap),
    }


def required_new_skills(gap):
    """Skills that need training: rating 0-2."""
    return gap[gap["rating"] <= 2].reset_index(drop=True)


def hidden_optional(gap, used_in_tasks, have_task_data):
    """Optional skills to leave out of the focused path.

    Essential skills are never hidden. An optional skill stays in the path
    if at least one task of the target occupation uses it (task_skills).
    Without task data for the target, nothing can be judged, so nothing is
    hidden. Returns a set of skill IDs.
    """
    if not have_task_data:
        return set()
    needed = required_new_skills(gap)
    optional = needed[needed["essential"] == 0]
    return set(optional["skill_id"]) - set(used_in_tasks)


def learning_path(gap, hide=()):
    """Order the skills to learn into three stages.

    Stage 1: essential knowledge (understand the concepts first)
    Stage 2: essential skills/competences (then apply them)
    Stage 3: optional skills
    Within a stage: highest priority first.
    """
    path = required_new_skills(gap)
    path = path[~path["skill_id"].isin(set(hide))].reset_index(drop=True)
    if path.empty:
        path["stage"] = pd.Series(dtype=int)
        path["step"] = pd.Series(dtype=int)
        return path

    def stage(row):
        if row["essential"] == 1:
            return 1 if row["skill_type"] == "knowledge" else 2
        return 3

    path["stage"] = path.apply(stage, axis=1)
    path = path.sort_values(["stage", "priority", "skill"],
                            ascending=[True, False, True]).reset_index(drop=True)
    path["step"] = range(1, len(path) + 1)
    return path


def progress_share(statuses):
    """Share of path skills marked Completed."""
    values = list(statuses)
    if not values:
        return None
    return sum(v == "Completed" for v in values) / len(values)

