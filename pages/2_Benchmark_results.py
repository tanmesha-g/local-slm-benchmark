"""Benchmark results: one stored run at a time, models compared on that run."""
import json

import plotly.express as px
import streamlit as st

from slmbench.dashboard_style import CATEGORIES, CLEAR_DIFFERENCE_TESTS, MODEL_COLOURS
from slmbench.dashboard_common import choose_run, load_results, load_rubric, load_tests

st.set_page_config(page_title="Benchmark results", layout="wide")
st.title(":material/trophy: Benchmark results")


run_id = choose_run()
results = load_results(run_id)
round1 = results[results["round"] == 1]                   # quality is scored on round 1
scored = round1[round1["passed"].notna()]                 # automatic scores only (summaries left out)
models = list(MODEL_COLOURS)


# ---------------- Verdict, worked out from the pre-set rule ----------------
def verdict(passes):
    best = max(passes.values())
    lower = [m for m, n in passes.items() if best - n > CLEAR_DIFFERENCE_TESTS]
    if not lower:
        return "No clear difference"
    return " and ".join(m.split()[0] for m in lower) + " clearly lower"


# ---------------- One card per category ----------------
st.subheader("Automatic scores (round 1)")
columns = st.columns(len(CATEGORIES))
for column, (category, category_name) in zip(columns, CATEGORIES):
    rows = scored[scored["category"] == category]
    total = rows["test_id"].nunique()                     # how many tests are marked by code
    passes = {m: int(rows.loc[rows["model_label"] == m, "passed"].sum()) for m in models}

    with column.container(border=True):
        st.caption(category_name)
        st.markdown(f"**{verdict(passes)}**")
        chart_data = {"model": models,
                      "passed": [passes[m] for m in models],
                      "label": [f"{passes[m]}/{total}" for m in models]}
        fig = px.bar(chart_data, x="passed", y="model", orientation="h", text="label",
                     color="model", color_discrete_map=MODEL_COLOURS, range_x=[0, total])
        fig.update_layout(height=170, showlegend=False, margin=dict(l=0, r=0, t=0, b=0),
                          xaxis_title=None, yaxis_title=None, xaxis_visible=False,
                          yaxis={"categoryorder": "array", "categoryarray": models[::-1]})
        st.plotly_chart(fig, width="stretch", config={"displayModeBar": False},
                        key=f"chart_{category}")

st.caption(f"Rule fixed before the run: a difference of {CLEAR_DIFFERENCE_TESTS} tests or fewer "
           "is reported as no clear difference. Summaries are scored by a person and shown separately.")


# ---------------- Consistency across the 3 rounds ----------------
st.subheader(":material/repeat: Consistency across rounds")
changed = {}
for m in models:
    answers = results[results["model_label"] == m].groupby("test_id")["answer"].nunique()
    changed[m] = answers[answers > 1].index.tolist()      # tests whose answer differed between rounds

columns = st.columns(len(models))
for column, m in zip(columns, models):
    total_tests = results.loc[results["model_label"] == m, "test_id"].nunique()
    column.metric(m, f"{total_tests - len(changed[m])}/{total_tests} identical")

if any(changed.values()):
    st.warning("Some answers changed between rounds. The scores above use round 1 (rule fixed before "
               "the run); here are the automatic passes of every round, so the difference is visible.")
    per_round = (results[results["passed"].notna()]
                 .groupby(["category", "model_label", "round"])["passed"].sum()
                 .unstack("round").astype(int))
    st.dataframe(per_round)
else:
    st.success("Every model gave word-for-word the same answers in all 3 rounds.")


# ---------------- Speed race ----------------
st.subheader(":material/bolt: Speed race")
speeds = []
for m in models:
    rows = results[results["model_label"] == m]
    per_round = [rows.loc[rows["round"] == r, "output_tokens"].sum() / rows.loc[rows["round"] == r, "eval_s"].sum()
                 for r in sorted(rows["round"].unique())]
    speeds.append({"model": m, "speed": sorted(per_round)[len(per_round) // 2],   # median of the rounds
                   "label": f"{sorted(per_round)[len(per_round) // 2]:.1f} tok/s"})
speeds.sort(key=lambda row: row["speed"], reverse=True)

fig = px.bar(speeds, x="speed", y="model", orientation="h", text="label",
             color="model", color_discrete_map=MODEL_COLOURS)
fig.update_layout(height=200, showlegend=False, margin=dict(l=0, r=0, t=0, b=0),
                  xaxis_title=None, yaxis_title=None, xaxis_visible=False,
                  yaxis={"categoryorder": "array", "categoryarray": [row["model"] for row in speeds][::-1]})
st.plotly_chart(fig, width="stretch", config={"displayModeBar": False}, key="speed")
st.caption("Writing speed = all generated tokens ÷ all generation time, per round; the median of the "
           "rounds is shown. Loading time is not included.")


# ---------------- Human summary scores ----------------
st.subheader(":material/person: Summary scores (human)")
rubric = load_rubric(run_id)
if rubric.empty:
    st.info("No human summary scores for this run.")
else:
    st.caption(f"Scored by {rubric['scorer'].iloc[0]} · method: {rubric['method'].iloc[0]} · "
               "3 summaries per category per model, each out of 8. Kept separate from the automatic scores.")
    for category in ["general", "fintech"]:
        rows = rubric[rubric["category"] == category]
        table = (rows.groupby("model_label")[["total", "correctness", "completeness", "relevance", "conciseness"]]
                 .sum().reindex(models))
        table.columns = ["Total /24", "Correctness /6", "Completeness /6", "Relevance /6", "Conciseness /6"]
        table.index.name = "Model"
        with st.container(border=True):
            st.caption("A General" if category == "general" else "B Fintech")
            st.dataframe(table, width="stretch")


# ---------------- Same question, three answers ----------------
st.subheader(":material/visibility: Same question, three answers")
tests = load_tests()
test_ids = sorted(round1["test_id"].unique())
test_id = st.selectbox("Test", test_ids,
                       format_func=lambda t: f"{t} · {tests[t]['task_type'].replace('_', ' ')}")
test = tests[test_id]

with st.expander("Question sent to the models"):
    st.text(test["instruction"] + ("\n\nText:\n" + test["input_text"] if test["input_text"] else ""))
if test["scoring_method"] == "human_rubric":
    st.markdown("**Key points a good summary should contain:**")
    st.markdown("\n".join(f"- {point}" for point in test["expected"]["key_points"]))
else:
    st.markdown("**Expected answer:**")
    st.code(json.dumps(test["expected"], ensure_ascii=False, indent=2), language="json", wrap_lines=True)

columns = st.columns(len(models))
for column, m in zip(columns, models):
    row = round1[(round1["model_label"] == m) & (round1["test_id"] == test_id)].iloc[0]
    with column.container(border=True):
        st.markdown(f'<div style="height:4px;background:{MODEL_COLOURS[m]};border-radius:2px"></div>',
                    unsafe_allow_html=True)
        st.markdown(f"**{m}**")
        if row["passed"] == 1:
            st.markdown(":green[:material/check: Pass]")
        elif row["passed"] == 0:
            st.markdown(f":red[:material/close: Fail] · score {row['score']:.2f}")
        else:
            human = rubric[(rubric["model_label"] == m) & (rubric["test_id"] == test_id)]
            st.markdown(f"Human score: **{int(human['total'].iloc[0])}/8**" if not human.empty
                        else "Not scored yet")
        st.code(row["answer"], language=None, wrap_lines=True)
