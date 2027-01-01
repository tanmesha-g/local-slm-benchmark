"""Step 9.5: save the owner's summary scores into the rubric_scores table, then show totals per model.
Usage:  python import_rubric_scores.py data/rubric_scores_run1.json"""
import json
import sys

from slmbench.storage import connect, create_tables

if len(sys.argv) != 2:
    sys.exit("Please give the scores file, e.g.  python import_rubric_scores.py data/rubric_scores_run1.json")

with open(sys.argv[1], encoding="utf-8") as f:
    data = json.load(f)

conn = connect()
create_tables(conn)

saved = 0
for s in data["scores"]:
    # Find the answer this score belongs to
    row = conn.execute("""SELECT result_id FROM results
                          WHERE run_id = ? AND round = ? AND model_name = ? AND test_id = ?""",
                       (s["run_id"], s["round"], s["model_name"], s["test_id"])).fetchone()
    if row is None:
        sys.exit(f"No answer found for item {s['item']} ({s['model_label']}, {s['test_id']}) - nothing saved.")
    result_id = row[0]

    # Skip answers that already have a score (rubric_scores allows one score per answer)
    if conn.execute("SELECT 1 FROM rubric_scores WHERE result_id = ?", (result_id,)).fetchone():
        continue

    conn.execute("""INSERT INTO rubric_scores (result_id, key_points_covered, key_points_total,
                        completeness, correctness, relevance, conciseness, total,
                        scorer, method, notes, scored_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                 (result_id, s["key_points_covered"], s["key_points_total"], s["completeness"],
                  s["correctness"], s["relevance"], s["conciseness"], s["total"],
                  data["scorer"], data["method"], s.get("notes"), data["scored_at"]))
    saved += 1

conn.commit()
print(f"Saved {saved} new scores ({len(data['scores'])} in the file)\n")

# ---- Check: join the scores to their answers and total them per category and model ----
print("Summary scores per category and model (total out of 24 = 3 summaries x 8):")
for row in conn.execute("""SELECT r.category, r.model_label, SUM(s.total), SUM(s.correctness),
                                  SUM(s.completeness), COUNT(*)
                           FROM rubric_scores AS s
                           JOIN results AS r ON r.result_id = s.result_id
                           GROUP BY r.category, r.model_label
                           ORDER BY r.category, r.model_label"""):
    category, model, total, correctness, completeness, count = row
    print(f"  {category:<8} {model:<13} total {total}/24 | correctness {correctness}/6 | "
          f"completeness {completeness}/6 | {count} summaries")

conn.close()
