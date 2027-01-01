"""Shared look of the dashboard: one fixed colour per model, and the category names."""

MODEL_COLOURS = {
    "Llama 3.2 3B": "#D85A30",   # coral
    "Qwen 3.5 4B": "#7F77DD",    # purple
    "Gemma 4 E2B": "#1D9E75",    # teal
}

CATEGORIES = [                   # (value stored in the database, name shown on the page)
    ("general", "A General"),
    ("fintech", "B Fintech"),
    ("knowledge", "C Knowledge (reported separately)"),
]

CLEAR_DIFFERENCE_TESTS = 2       # pre-set rule: a difference of 2 tests or fewer = "no clear difference"