"""Read stored results from the database as pandas tables (DataFrames) for the dashboard."""
import pandas as pd

from slmbench.storage import connect


def read_table(sql, params=()):
    """Run one SELECT query and return the answer as a pandas DataFrame."""
    conn = connect()
    try:
        return pd.read_sql_query(sql, conn, params=params)
    finally:
        conn.close()                          # always close, even if the query fails


def benchmark_runs():
    """All complete benchmark runs (quick test runs left out), newest first."""
    return read_table("""SELECT run_id, started, dataset_version, options_json, preheat_minutes
                         FROM runs
                         WHERE run_type = 'benchmark' AND status = 'complete'
                         ORDER BY started DESC""")


def run_results(run_id):
    """Every answer of one run (all models, all rounds)."""
    return read_table("SELECT * FROM results WHERE run_id = ?", (run_id,))


def run_rubric_scores(run_id):
    """Human summary scores of one run, joined to the answers they belong to."""
    return read_table("""SELECT r.test_id, r.category, r.model_label, s.key_points_covered,
                                s.key_points_total, s.completeness, s.correctness, s.relevance,
                                s.conciseness, s.total, s.scorer, s.method
                         FROM rubric_scores AS s
                         JOIN results AS r ON r.result_id = s.result_id
                         WHERE r.run_id = ?""", (run_id,))


def playground_history(limit=10):
    """The most recent Playground answers (newest first)."""
    return read_table("""SELECT r.timestamp, r.model_label, r.temperature, r.options_json,
                                r.ttft_s, r.wall_s, r.tokens_per_s, r.output_tokens, r.done_reason,
                                r.block_load_s, r.peak_runner_ram_mb, r.prompt, r.answer
                         FROM results AS r JOIN runs AS u ON u.run_id = r.run_id
                         WHERE u.run_type = 'playground'
                         ORDER BY r.result_id DESC LIMIT ?""", (limit,))


def temperature_runs():
    """All temperature experiments, newest first (notes holds the experiment's set-up as JSON)."""
    return read_table("""SELECT run_id, started, status, notes FROM runs
                         WHERE run_type = 'temperature' ORDER BY run_id DESC""")


def latest_run_id(run_type):
    """The newest run of one type (e.g. 'comparison'), or None if there is none."""
    table = read_table("SELECT MAX(run_id) AS run_id FROM runs WHERE run_type = ?", (run_type,))
    value = table["run_id"].iloc[0]
    return None if value is None or value != value else int(value)    # value != value: empty (NaN)
