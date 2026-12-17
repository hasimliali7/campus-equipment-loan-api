"""All raw SQL lives here. Routers never write SQL themselves.

Every value reaches SQLite through a "?" placeholder, never through string
formatting, which prevents SQL injection. The only f-string builds the list of
column names in UPDATE, and those names are checked against a whitelist first.
"""
import sqlite3
from typing import Any, Optional

UPDATABLE_FIELDS = frozenset(
    {
        "item_name",
        "borrower_name",
        "quantity",
        "deposit_amount",
        "condition_on_loan",
        "status",
        "is_insured",
        "loan_date",
        "due_date",
    }
)


def create_loan(conn: sqlite3.Connection, data: dict[str, Any]) -> dict[str, Any]:
    """INSERT a new loan (status uses the database default 'active')."""
    cursor = conn.execute(
        """
        INSERT INTO loans (item_name, borrower_name, quantity, deposit_amount,
                           condition_on_loan, is_insured, loan_date, due_date)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            data["item_name"],
            data["borrower_name"],
            data["quantity"],
            data["deposit_amount"],
            data["condition_on_loan"],
            data["is_insured"],
            data["loan_date"],
            data["due_date"],
        ),
    )
    conn.commit()
    created = get_loan(conn, int(cursor.lastrowid))  # lastrowid = new AUTOINCREMENT id
    assert created is not None
    return created


def get_loan(conn: sqlite3.Connection, loan_id: int) -> Optional[dict[str, Any]]:
    """SELECT one loan by id, or None when it does not exist."""
    row = conn.execute("SELECT * FROM loans WHERE id = ?", (loan_id,)).fetchone()
    return dict(row) if row else None


def list_loans(
    conn: sqlite3.Connection,
    status: Optional[str] = None,
    borrower: Optional[str] = None,
    limit: int = 20,
    offset: int = 0,
) -> list[dict[str, Any]]:
    """SELECT many loans with optional filters and pagination."""
    conditions: list[str] = []  # fixed text only, never user input
    params: list[Any] = []

    if status is not None:
        conditions.append("status = ?")
        params.append(status)
    if borrower is not None:
        conditions.append("borrower_name LIKE ?")
        params.append(f"%{borrower}%")

    where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    rows = conn.execute(
        f"SELECT * FROM loans {where} ORDER BY id LIMIT ? OFFSET ?",
        (*params, limit, offset),
    ).fetchall()
    return [dict(row) for row in rows]


def update_loan(
    conn: sqlite3.Connection, loan_id: int, changes: dict[str, Any]
) -> Optional[dict[str, Any]]:
    """UPDATE only the given columns. Returns the new row, or None if no such id."""
    unknown = set(changes) - UPDATABLE_FIELDS
    if unknown:
        raise ValueError(f"cannot update unknown columns: {sorted(unknown)}")
    if not changes:
        return get_loan(conn, loan_id)

    set_clause = ", ".join(f"{column} = ?" for column in changes)
    cursor = conn.execute(
        f"UPDATE loans SET {set_clause} WHERE id = ?",
        (*changes.values(), loan_id),
    )
    conn.commit()
    if cursor.rowcount == 0:  # no row had this id
        return None
    return get_loan(conn, loan_id)


def delete_loan(conn: sqlite3.Connection, loan_id: int) -> bool:
    """DELETE one loan. True if a row was deleted, False if the id was unknown."""
    cursor = conn.execute("DELETE FROM loans WHERE id = ?", (loan_id,))
    conn.commit()
    return cursor.rowcount > 0
