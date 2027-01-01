"""SQLite storage: one database file with three tables (runs, results, rubric_scores)."""
import json
import os
import sqlite3

DB_PATH = "results/benchmark.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    run_id            INTEGER PRIMARY KEY AUTOINCREMENT,
    run_type          TEXT NOT NULL,          -- benchmark, quick, playground, temperature ...
    status            TEXT,                   -- in progress / complete
    started           TEXT,
    finished          TEXT,
    dataset_version   TEXT,
    options_json      TEXT,                   -- generation settings used, as JSON text
    preheat_minutes   REAL,
    round_orders_json TEXT,
    source_file       TEXT,                   -- the JSON backup file of this run, if any
    notes             TEXT
);

CREATE TABLE IF NOT EXISTS results (
    result_id               INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id                  INTEGER NOT NULL REFERENCES runs(run_id),
    round                   INTEGER,
    position_in_round       INTEGER,
    model_name              TEXT NOT NULL,
    model_label             TEXT,
    test_id                 TEXT,             -- empty for playground prompts
    category                TEXT,
    task_type               TEXT,
    timestamp               TEXT,
    temperature             REAL,
    options_json            TEXT,
    prompt                  TEXT,             -- filled for playground prompts
    answer                  TEXT,
    thinking_present        INTEGER,          -- 0 = no, 1 = yes
    done_reason             TEXT,
    ttft_s                  REAL,
    wall_s                  REAL,
    load_s                  REAL,
    prompt_eval_s           REAL,
    eval_s                  REAL,
    total_s                 REAL,
    prompt_tokens           INTEGER,
    output_tokens           INTEGER,
    tokens_per_s            REAL,
    output_chars            INTEGER,
    chars_per_s             REAL,
    peak_runner_ram_mb      REAL,
    runner_cpu_pct          REAL,
    system_cpu_pct          REAL,
    free_ram_before_load_mb REAL,
    ram_warning             INTEGER,
    block_load_s            REAL,
    score                   REAL,             -- automatic score 0-1 (empty for summaries)
    passed                  INTEGER,          -- 1 = pass, 0 = fail, empty = human review
    score_details_json      TEXT
);

CREATE TABLE IF NOT EXISTS rubric_scores (
    rubric_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    result_id          INTEGER NOT NULL UNIQUE REFERENCES results(result_id),
    key_points_covered INTEGER,
    key_points_total   INTEGER,
    completeness       INTEGER,
    correctness        INTEGER,
    relevance          INTEGER,
    conciseness        INTEGER,
    total              INTEGER,               -- out of 8
    scorer             TEXT,
    method             TEXT,                  -- e.g. "human, blind"
    notes              TEXT,
    scored_at          TEXT
);
"""


def connect(path=DB_PATH):
    """Open the database file (it is created if it does not exist yet)."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA foreign_keys = ON")      # make SQLite check the links between tables
    return conn


def create_tables(conn):
    """Create the three tables if they are not there yet. Safe to run many times."""
    conn.executescript(SCHEMA)
    conn.commit()


# ---------------- Saving data ----------------

# Fields copied from a result dictionary into a results row, in this order
RESULT_FIELDS = ["round", "position_in_round", "model_label", "test_id", "category", "task_type",
                 "timestamp", "prompt", "answer", "done_reason", "ttft_s", "wall_s", "load_s",
                 "prompt_eval_s", "eval_s", "total_s", "prompt_tokens", "output_tokens",
                 "tokens_per_s", "output_chars", "chars_per_s", "peak_runner_ram_mb",
                 "runner_cpu_pct", "system_cpu_pct", "free_ram_before_load_mb", "block_load_s"]


def create_run(conn, run_type, started, dataset_version=None, options=None,
               preheat_minutes=None, round_orders=None, source_file=None, notes=None):
    """Add one row to the runs table and return its new run_id."""
    cursor = conn.execute(
        """INSERT INTO runs (run_type, status, started, dataset_version, options_json,
                             preheat_minutes, round_orders_json, source_file, notes)
           VALUES (?, 'in progress', ?, ?, ?, ?, ?, ?, ?)""",
        (run_type, started, dataset_version, json.dumps(options), preheat_minutes,
         json.dumps(round_orders), source_file, notes))
    return cursor.lastrowid


def add_results(conn, run_id, records, options):
    """Add one row to the results table for every record (one record = one answer)."""
    columns = ["run_id", "model_name", "temperature", "options_json", "thinking_present",
               "ram_warning", "score", "passed", "score_details_json"] + RESULT_FIELDS
    placeholders = ", ".join("?" for _ in columns)
    sql = f"INSERT INTO results ({', '.join(columns)}) VALUES ({placeholders})"

    rows = []
    for r in records:
        score = r.get("score") or {}
        passed = score.get("passed")
        row = [run_id, r["model"], options.get("temperature"), json.dumps(options),
               int(bool(r.get("thinking_present"))), int(bool(r.get("ram_warning"))),
               score.get("score"), None if passed is None else int(passed),
               json.dumps(score.get("details"), ensure_ascii=False)]
        row += [r.get(field) for field in RESULT_FIELDS]
        rows.append(row)
    conn.executemany(sql, rows)


def finish_run(conn, run_id, status, finished):
    """Record that a run has ended (status 'complete', or what happened)."""
    conn.execute("UPDATE runs SET status = ?, finished = ? WHERE run_id = ?",
                 (status, finished, run_id))
