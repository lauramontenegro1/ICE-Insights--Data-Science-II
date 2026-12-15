import html

import streamlit as st

import dashboard2_jobmatching as jobmatching
from common_data import get_user_skill_idx, load_model, load_skill_ids

MAX_CHIPS = 40  # skills mostradas na grade "Identified skills" antes do "+N more"

st.markdown(
    """
    <style>
    .chip{display:inline-block;padding:2px 10px;margin:3px 6px 3px 0;border-radius:6px;
          border:1px solid rgba(128,128,128,.45);font-size:.85rem;line-height:1.5}
    .chip-priority{border-color:#f59e0b}
    .chip-ok{border-color:#16a34a}
    .tag{display:inline-block;padding:0 8px;margin-left:6px;border-radius:10px;font-size:.72rem;
         background:rgba(245,158,11,.18);color:#d97706;font-weight:600}
    .avatar{width:52px;height:52px;border-radius:12px;background:#2563eb;color:#fff;
            display:flex;align-items:center;justify-content:center;font-weight:700;font-size:1.1rem}
    </style>
    """,
    unsafe_allow_html=True,
)


def chips(labels, kind=""):
    cls = {"priority": "chip chip-priority", "ok": "chip chip-ok"}.get(kind, "chip")
    tag = '<span class="tag">Priority</span>' if kind == "priority" else ""
    if kind == "priority":
        return "".join(f'<div style="margin:4px 0"><span class="{cls}">{html.escape(l)}</span>{tag}</div>'
                       for l in labels)
    return "".join(f'<span class="{cls}">{html.escape(l)}</span>' for l in labels)


M, occ_ids, occ_titles, skill_names = load_model()
skill_ids = load_skill_ids()

# ---- Entradas vindas de outras páginas (st.session_state) ----
cur_id = st.session_state.get("current_occupation_id")
tgt_id = st.session_state.get("target_occupation_id")
if cur_id not in occ_ids or tgt_id not in occ_ids:
    st.title("Your skills dashboard")
    st.info("Choose an occupation first.")
    st.page_link("recommended_occ.py", label="Go to Recommended Occupation")
    st.stop()

cur_idx, tgt_idx = occ_ids.index(cur_id), occ_ids.index(tgt_id)
have_idx, is_demo = get_user_skill_idx(M, cur_idx)   # skills DO USUÁRIO
profile = st.session_state.get("user_profile", {})   # opcional: {"name": ..., "headline": ...}
target_score = st.session_state.get("target_score")  # score do job matching (opcional)

# ---- Cálculos ----
has_all, missing_all = jobmatching.skill_gap(M, tgt_idx, have_idx, 0.5)
essential_has = [(k, w) for k, w in has_all if w >= 1.0]
optional_has = [(k, w) for k, w in has_all if w < 1.0]
essential_missing = [(k, w) for k, w in missing_all if w >= 1.0]
optional_missing = [(k, w) for k, w in missing_all if w < 1.0]
match = jobmatching.role_match(M, tgt_idx, have_idx)

# Guarda as skills faltantes para a página de plano de aprendizado
st.session_state["missing_skill_ids"] = [skill_ids[k] for k, _ in essential_missing + optional_missing]
st.session_state["missing_skills"] = [skill_names[k] for k, _ in essential_missing + optional_missing]

# ---- Cabeçalho ----
st.title("Your skills dashboard")
st.caption(f"See what you already bring and the specific skills to develop for your selected "
           f"{occ_titles[tgt_idx]} path.")

if is_demo:
    st.info("Demo mode: your skills were not provided yet, so the essential skills of your current "
            "occupation are being used as your skills.")

# ---- Banner: ocupação escolhida no job matching ----
with st.container(border=True):
    b1, b2 = st.columns([4, 1], vertical_alignment="center")
    b1.caption("SELECTED IN JOB MATCHING")
    b1.markdown(f"**{occ_titles[tgt_idx]}**")
    parts = ([f"{target_score:.0%} match"] if target_score is not None else []) + \
            [f"{len(essential_missing)} essential skills to learn"]
    b1.caption(" · ".join(parts))
    if b2.button("Change occupation", width="stretch"):
        st.switch_page("recommended_occ.py")

# ---- Resumo do perfil ----
name = profile.get("name") or "Your profile"
headline = profile.get("headline") or occ_titles[cur_idx]
initials = "".join(w[0] for w in name.split()[:2]).upper() or "?"
with st.container(border=True):
    p1, p2, p3, p4 = st.columns([3, 1, 1, 1], vertical_alignment="center")
    p1.markdown(
        f'<div style="display:flex;gap:12px;align-items:center"><div class="avatar">{html.escape(initials)}</div>'
        f'<div><div style="font-size:.7rem;opacity:.6">PROFILE SUMMARY</div>'
        f'<div style="font-weight:600">{html.escape(name)}</div>'
        f'<div style="font-size:.85rem;opacity:.7">{html.escape(headline)}</div></div></div>',
        unsafe_allow_html=True,
    )
    p2.metric("skills identified", len(have_idx))
    p3.metric("skills matched", len(has_all))
    p4.metric("role match", f"{match:.0%}")

# ---- Skills que já tem para o cargo + lacunas prioritárias ----
left, right = st.columns([3, 2], gap="medium")

with left.container(border=True):
    st.markdown("**Your strongest skills for this role**")
    st.caption(f"Skills you already have that {occ_titles[tgt_idx]} requires")
    if not has_all:
        st.write("No overlap with this role yet.")
    if essential_has:
        st.markdown("Essential")
        st.markdown(chips([skill_names[k] for k, _ in essential_has], "ok"), unsafe_allow_html=True)
    if optional_has:
        st.markdown("Optional")
        st.markdown(chips([skill_names[k] for k, _ in optional_has], "ok"), unsafe_allow_html=True)

with right.container(border=True):
    st.markdown("**Priority skill gaps**")
    st.caption(f"Required for {occ_titles[tgt_idx]} path")
    if not essential_missing:
        st.write("No essential skill gaps.")
    st.markdown(chips([skill_names[k] for k, _ in essential_missing[:6]], "priority"),
                unsafe_allow_html=True)
    rest = essential_missing[6:] + optional_missing
    if rest:
        with st.expander(f"{len(rest)} more skills"):
            st.markdown(chips([skill_names[k] for k, _ in rest]), unsafe_allow_html=True)

# ---- Todas as skills identificadas do usuário ----
with st.container(border=True):
    h1, h2 = st.columns([4, 1], vertical_alignment="center")
    h1.markdown("**Identified skills**")
    h2.caption(f"{len(have_idx)} confirmed")
    names = sorted(skill_names[k] for k in have_idx)
    extra = f'<span class="chip">+{len(names) - MAX_CHIPS} more</span>' if len(names) > MAX_CHIPS else ""
    st.markdown(chips(names[:MAX_CHIPS]) + extra, unsafe_allow_html=True)

st.page_link("recommended_occ.py", label="Back to recommendations")
