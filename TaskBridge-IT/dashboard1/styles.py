"""Shared visual tokens: adjust these after the team finalises Figma.
Native Streamlit theme lives in .streamlit/config.toml. No brittle CSS overrides.
"""
PRIMARY = '#2563EB'
TEXT = '#1E293B'
MUTED = '#64748B'
CATEGORY_COLORS = {
    'Low': '#15803D', 'Moderate': '#B45309', 'High': '#B91C1C',
    'Unknown': '#94A3B8', 'Scored (unclassified)': PRIMARY,
}
PLOT_HEIGHT = 280
MAX_TASK_BARS = 15

# Neutral colours for exposure types, not risk grades.
OPENAI_COLORS = {
    'Direct exposure (E1)': '#4279BD',
    'Tool-assisted exposure (E2)': '#9182CD',
    'No exposure (E0)': '#9CA3AF',
    'Unknown': '#D1D5DB',
}
