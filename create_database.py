"""Step 9.1: create the database file and its tables, then list what is inside."""
from slmbench.storage import DB_PATH, connect, create_tables

conn = connect()
create_tables(conn)

tables = conn.execute("SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name").fetchall()
print(f"Database: {DB_PATH}")
for (name,) in tables:
    if name == "sqlite_sequence":         # SQLite's own helper table for AUTOINCREMENT
        continue
    columns = conn.execute(f"PRAGMA table_info({name})").fetchall()
    rows = conn.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0]
    print(f"  {name}: {len(columns)} columns, {rows} rows")

conn.close()
