"""SQLite connection handling and schema creation (raw SQL, no ORM)."""
import sqlite3
from collections.abc import Iterator
from contextlib import closing

from app import config

# The CHECK constraints repeat the Pydantic rules on purpose: Pydantic protects
# the API boundary, the database protects the data even if someone writes to
# the .db file by another route (a script, a future endpoint, a manual edit).
SCHEMA = """
CREATE TABLE IF NOT EXISTS loans (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    item_name         TEXT    NOT NULL CHECK (length(item_name) BETWEEN 3 AND 100),
    borrower_name     TEXT    NOT NULL CHECK (length(borrower_name) BETWEEN 2 AND 80),
    quantity          INTEGER NOT NULL CHECK (quantity BETWEEN 1 AND 10),
    deposit_amount    REAL    NOT NULL CHECK (deposit_amount >= 0),
    condition_on_loan TEXT    NOT NULL CHECK (condition_on_loan IN ('new', 'good', 'worn')),
    status            TEXT    NOT NULL DEFAULT 'active'
                              CHECK (status IN ('active', 'returned', 'overdue')),
    is_insured        INTEGER NOT NULL DEFAULT 0 CHECK (is_insured IN (0, 1)),
    loan_date         TEXT    NOT NULL,
    due_date          TEXT    NOT NULL
);
"""


def init_db() -> None:
    """Create the table if it does not exist yet. Called once at startup."""
    with closing(sqlite3.connect(config.DATABASE_PATH)) as conn:
        conn.executescript(SCHEMA)
        conn.commit()


def get_db() -> Iterator[sqlite3.Connection]:
    """FastAPI dependency: one connection per request, always closed afterwards.

    check_same_thread=False is needed because FastAPI runs sync endpoints and
    dependencies in a thread pool, so the connection may be used from a
    different thread than the one that created it. It is safe here because a
    connection is never shared between two requests.
    """
    conn = sqlite3.connect(config.DATABASE_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row  # rows behave like dicts: row["item_name"]
    try:
        yield conn
    finally:
        conn.close()
