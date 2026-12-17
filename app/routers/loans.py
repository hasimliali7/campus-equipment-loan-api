"""CRUD endpoints for /loans. All of them require the bearer token."""
import sqlite3
from datetime import date
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app import repository
from app.auth import require_token
from app.database import get_db
from app.schemas import (
    LoanCreate,
    LoanPatch,
    LoanRead,
    LoanReplace,
    StatusType,
    validate_loan_dates,
)

router = APIRouter(
    prefix="/loans",
    tags=["loans"],
    dependencies=[Depends(require_token)],  # protects every route in this router
)

DbDep = Annotated[sqlite3.Connection, Depends(get_db)]


def _get_or_404(db: sqlite3.Connection, loan_id: int) -> dict:
    loan = repository.get_loan(db, loan_id)
    if loan is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Loan {loan_id} not found")
    return loan


@router.post("", response_model=LoanRead, status_code=status.HTTP_201_CREATED)
def create_loan(payload: LoanCreate, db: DbDep) -> LoanRead:
    """Register a new equipment loan. The id and status are set by the server."""
    created = repository.create_loan(db, payload.model_dump(mode="json"))
    return LoanRead.model_validate(created)


@router.get("", response_model=list[LoanRead])
def list_loans(
    db: DbDep,
    status_filter: Annotated[Optional[StatusType], Query(alias="status")] = None,
    borrower: Annotated[Optional[str], Query(min_length=2, max_length=80)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[LoanRead]:
    """List loans, optionally filtered by status or borrower name, with paging."""
    rows = repository.list_loans(db, status_filter, borrower, limit, offset)
    return [LoanRead.model_validate(row) for row in rows]


@router.get("/{loan_id}", response_model=LoanRead)
def get_loan(loan_id: int, db: DbDep) -> LoanRead:
    """Return one loan, or 404."""
    return LoanRead.model_validate(_get_or_404(db, loan_id))


@router.put("/{loan_id}", response_model=LoanRead)
def replace_loan(loan_id: int, payload: LoanReplace, db: DbDep) -> LoanRead:
    """Replace every editable field of a loan (full update)."""
    _get_or_404(db, loan_id)
    updated = repository.update_loan(db, loan_id, payload.model_dump(mode="json"))
    return LoanRead.model_validate(updated)


@router.patch("/{loan_id}", response_model=LoanRead)
def patch_loan(loan_id: int, payload: LoanPatch, db: DbDep) -> LoanRead:
    """Change only the fields that were sent (partial update)."""
    existing = _get_or_404(db, loan_id)
    changes = payload.model_dump(mode="json", exclude_unset=True)

    # Date rules must hold for the final result (old values + the changes).
    try:
        validate_loan_dates(
            date.fromisoformat(changes.get("loan_date", existing["loan_date"])),
            date.fromisoformat(changes.get("due_date", existing["due_date"])),
        )
    except ValueError as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(error)) from error

    updated = repository.update_loan(db, loan_id, changes)
    return LoanRead.model_validate(updated)


@router.delete("/{loan_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_loan(loan_id: int, db: DbDep) -> None:
    """Delete a loan record, or 404 if it does not exist."""
    if not repository.delete_loan(db, loan_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Loan {loan_id} not found")
