"""Pydantic models: what the client may send and what the API returns."""
from datetime import date, timedelta
from typing import Annotated, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

MAX_LOAN_DAYS = 30

ConditionType = Literal["new", "good", "worn"]
StatusType = Literal["active", "returned", "overdue"]

# Reusable constrained types, shared by the create and patch models.
ItemName = Annotated[str, Field(min_length=3, max_length=100)]
BorrowerName = Annotated[str, Field(min_length=2, max_length=80)]
Quantity = Annotated[int, Field(ge=1, le=10)]
Deposit = Annotated[float, Field(ge=0, le=1000)]


def validate_loan_dates(loan_date: date, due_date: date) -> None:
    """Business rules about dates. Raises ValueError when a rule is broken.

    Used by the Pydantic models (create/replace) and by the PATCH route, where
    the rule must be checked on the merged old+new values.
    """
    if loan_date > date.today():
        raise ValueError("loan_date cannot be in the future")
    if due_date <= loan_date:
        raise ValueError("due_date must be after loan_date")
    if due_date > loan_date + timedelta(days=MAX_LOAN_DAYS):
        raise ValueError(f"loan period cannot exceed {MAX_LOAN_DAYS} days")


class LoanCreate(BaseModel):
    """Body of POST /loans. There is NO id and NO status: the server owns both."""

    # extra="forbid": unknown keys (for example "id") are rejected with 422.
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    item_name: ItemName
    borrower_name: BorrowerName
    quantity: Quantity
    deposit_amount: Deposit
    condition_on_loan: ConditionType
    is_insured: bool = False
    loan_date: date
    due_date: date

    @model_validator(mode="after")
    def check_dates(self) -> "LoanCreate":
        validate_loan_dates(self.loan_date, self.due_date)
        return self


class LoanReplace(LoanCreate):
    """Body of PUT /loans/{id}: a full replacement, so status is included."""

    status: StatusType


class LoanPatch(BaseModel):
    """Body of PATCH /loans/{id}: every field optional, at least one required."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    item_name: Optional[ItemName] = None
    borrower_name: Optional[BorrowerName] = None
    quantity: Optional[Quantity] = None
    deposit_amount: Optional[Deposit] = None
    condition_on_loan: Optional[ConditionType] = None
    status: Optional[StatusType] = None
    is_insured: Optional[bool] = None
    loan_date: Optional[date] = None
    due_date: Optional[date] = None

    @model_validator(mode="after")
    def check_something_was_sent(self) -> "LoanPatch":
        sent = self.model_fields_set  # names of fields the client really sent
        if not sent:
            raise ValueError("send at least one field to update")
        for name in sent:
            if getattr(self, name) is None:
                raise ValueError(f"{name} cannot be null")
        return self


class LoanRead(BaseModel):
    """Shape of every loan returned to the client (includes id and status)."""

    id: int
    item_name: str
    borrower_name: str
    quantity: int
    deposit_amount: float
    condition_on_loan: ConditionType
    status: StatusType
    is_insured: bool
    loan_date: date
    due_date: date
