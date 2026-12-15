"""Página PROVISÓRIA: o usuário escolhe a ocupação atual.
Substitua pela página real quando ela existir; basta gravar
st.session_state["current_occupation_id"] e ir para recommended_occupation.py.
"""
import streamlit as st

from common_data import load_model

_, occ_ids, occ_titles, _ = load_model()

st.title("Your Current Occupation")

options = sorted(range(len(occ_ids)), key=lambda i: occ_titles[i].lower())

# Se o usuário já escolheu antes, começa nela
default = 0
saved = st.session_state.get("current_occupation_id")
if saved in occ_ids:
    default = options.index(occ_ids.index(saved))

idx = st.selectbox(
    "Select (or type to search) your current occupation",
    options,
    index=default,
    format_func=lambda i: occ_titles[i],
)

if st.button("Find recommended occupations", type="primary"):
    # Atribuição normal (não usar key= no widget, senão o valor se perde ao navegar)
    st.session_state["current_occupation_id"] = occ_ids[idx]
    st.switch_page("recommended_occ.py")
