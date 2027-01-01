"""Step 9.2: copy a finished run from its JSON backup file into the database, then check it.
Usage:  python import_run_json.py results/benchmark_20261220_1233.json"""
import json
import os
import sys

from slmbench.storage import add_results, connect, create_run, create_tables, finish_run

if len(sys.argv) != 2:
    sys.exit("Please give the JSON file, e.g.  python import_run_json.py results/benchmark_20261220_1233.json")
json_path = os.path.normpath(sys.argv[1])     # same spelling every time (/ or \)

with open(json_path, encoding="utf-8") as f:
    run = json.load(f)

conn = connect()
create_tables(conn)

# Stop if this file was imported before, so the same answers are never stored twice
already = conn.execute("SELECT run_id FROM runs WHERE source_file = ?", (json_path,)).fetchone()
if already:
    sys.exit(f"Already imported as run_id {already[0]} - nothing done.")

run_id = create_run(conn, run["run_type"], run["started"], run["dataset_version"], run["options"],
                    run["preheat_minutes"], run["round_orders"], source_file=json_path,
                    notes="Imported from the JSON backup file")
add_results(conn, run_id, run["records"], run["options"])
finish_run(conn, run_id, run["status"], run["finished"])
conn.commit()                                   # save everything at once
print(f"Imported {len(run['records'])} records as run_id {run_id}\n")

# ---- Checks: ask the database questions and compare with what we know ----
print("Answers per model and round:")
for row in conn.execute("""SELECT model_label, round, COUNT(*) FROM results
                           WHERE run_id = ? GROUP BY model_label, round
                           ORDER BY model_label, round""", (run_id,)):
    print("  ", row)

print("\nRound 1 automatic passes per category (passed / scored):")
for row in conn.execute("""SELECT category, model_label, SUM(passed), COUNT(passed)
                           FROM results WHERE run_id = ? AND round = 1
                           GROUP BY category, model_label
                           ORDER BY category, model_label""", (run_id,)):
    print("  ", row)

conn.close()
