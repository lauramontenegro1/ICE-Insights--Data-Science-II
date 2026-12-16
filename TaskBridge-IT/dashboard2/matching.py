#code for the job occupation based on skill matching and ai exposure score
import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix
from sklearn.metrics.pairwise import cosine_similarity

# weight for each skill of the occupation
WEIGHTS = {"essential": 1.0, "optional": 0.5}

#mapping relation to weights
def map_weights(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["weight"] = df["relation_type"].map(WEIGHTS)
    return df

#put skills weights into matrix- row: occupations x columns: skills; 
def build_matrix(df: pd.DataFrame):
    occ = df["occupation_id"].astype("category")
    sk = df["skill_id"].astype("category")
    M = csr_matrix(
        (df["weight"].values, (occ.cat.codes, sk.cat.codes)),
        shape=(len(occ.cat.categories), len(sk.cat.categories)),
    )
    return M, list(occ.cat.categories), list(sk.cat.categories)

#occupations that are MORE ou EQUALLY exposed to AI than the current one (they cannot be recommended)
#for each row (occupation) it gets an exposure score in the array exposure
#when occupation's score is unknown it is blocked as well
def too_exposed_mask(exposure, current: int, exclude_unknown: bool = False):
    if exposure is None:
        return None
    exposure = np.asarray(exposure, dtype=float)
    if np.isnan(exposure[current]):
        return None
    blocked = exposure >= exposure[current]          
    if exclude_unknown:
        blocked = blocked | np.isnan(exposure)
    return blocked

#recommend occupations based on score calculated with cosine similarity 
def recommend(M, current: int, top_n: int = 10, exposure=None, exclude_unknown: bool = False):
    score = cosine_similarity(M[current], M).ravel()
    score[current] = -1  # take current occupation from recommendations
    blocked = too_exposed_mask(exposure, current, exclude_unknown)
    if blocked is not None:
        score[blocked] = -1  # AI exposure higher than current occupation: never recommended
    top = np.argsort(-score)[:top_n]
    top = top[score[top] >= 0]  # drop the removed ones (current occupation / too exposed)
    return top, score[top]

#JUST FOR TEST- SKILLS FROM USER SHOULD COME FROM OTHER PAGE
def skills_of_occupation(M, idx: int, min_importance: float = 1.0):
    """Return skill indices for a role, without attributing them to a person."""
    return np.where(M[idx].toarray().ravel() >= min_importance)[0].tolist()

#compare skills from user to skills needed
def skill_gap(M, tgt_idx: int, have_idx, min_importance: float = 1.0):
    tgt = M[tgt_idx].toarray().ravel()
    have = {int(k) for k in have_idx}
    important = np.where(tgt >= min_importance)[0]
    important = important[np.argsort(-tgt[important], kind="stable")]
    has = [(int(k), float(tgt[k])) for k in important if int(k) in have]
    missing = [(int(k), float(tgt[k])) for k in important if int(k) not in have]
    return has, missing

#how much the user have the skills needed
def role_match(M, tgt_idx: int, have_idx) -> float:
    """Fraction of total role weight covered."""
    role = M[tgt_idx].toarray().ravel()
    total = role.sum()
    if total == 0:
        return 0.0
    return float(role[list(have_idx)].sum() / total) if len(have_idx) else 0.0


