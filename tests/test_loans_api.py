"""End-to-end tests: real HTTP calls against the app and a throw-away SQLite file."""
import os
import tempfile
from datetime import date, timedelta
from pathlib import Path

# Settings must be set BEFORE the app is imported, because config reads them at import.
os.environ["DATABASE_PATH"] = str(Path(tempfile.mkdtemp()) / "test_loans.db")
os.environ["API_TOKEN"] = "test-token"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

AUTH = {"Authorization": "Bearer test-token"}


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as test_client:  # "with" runs the startup (creates the table)
        yield test_client


def make_payload(**overrides):
    today = date.today()
    payload = {
        "item_name": "Canon EOS 250D Camera",
        "borrower_name": "Aysel Mammadova",
        "quantity": 1,
        "deposit_amount": 50.0,
        "condition_on_loan": "good",
        "is_insured": True,
        "loan_date": today.isoformat(),
        "due_date": (today + timedelta(days=7)).isoformat(),
    }
    payload.update(overrides)
    return payload


def create(client, **overrides):
    response = client.post("/loans", json=make_payload(**overrides), headers=AUTH)
    assert response.status_code == 201, response.text
    return response.json()


def test_health_is_public(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_token_is_required(client):
    assert client.get("/loans").status_code == 401
    assert client.get("/loans", headers={"Authorization": "Bearer wrong"}).status_code == 401


def test_create_returns_201_with_generated_id_and_default_status(client):
    loan = create(client)
    assert isinstance(loan["id"], int)
    assert loan["status"] == "active"
    assert loan["item_name"] == "Canon EOS 250D Camera"


def test_client_cannot_send_id_or_status_on_create(client):
    for extra in ({"id": 99}, {"status": "returned"}):
        response = client.post("/loans", json=make_payload(**extra), headers=AUTH)
        assert response.status_code == 422


def test_quantity_must_be_positive(client):
    response = client.post("/loans", json=make_payload(quantity=0), headers=AUTH)
    assert response.status_code == 422


def test_item_name_too_short(client):
    response = client.post("/loans", json=make_payload(item_name="ab"), headers=AUTH)
    assert response.status_code == 422


def test_invalid_condition_rejected(client):
    response = client.post("/loans", json=make_payload(condition_on_loan="broken"), headers=AUTH)
    assert response.status_code == 422


def test_due_date_must_be_after_loan_date(client):
    today = date.today().isoformat()
    response = client.post("/loans", json=make_payload(due_date=today), headers=AUTH)
    assert response.status_code == 422


def test_loan_date_cannot_be_in_future(client):
    tomorrow = date.today() + timedelta(days=1)
    payload = make_payload(
        loan_date=tomorrow.isoformat(), due_date=(tomorrow + timedelta(days=3)).isoformat()
    )
    assert client.post("/loans", json=payload, headers=AUTH).status_code == 422


def test_loan_period_cannot_exceed_30_days(client):
    due = (date.today() + timedelta(days=31)).isoformat()
    assert client.post("/loans", json=make_payload(due_date=due), headers=AUTH).status_code == 422


def test_get_one_and_404(client):
    loan = create(client)
    assert client.get(f"/loans/{loan['id']}", headers=AUTH).json()["id"] == loan["id"]
    assert client.get("/loans/999999", headers=AUTH).status_code == 404


def test_list_filters_by_status(client):
    loan = create(client, borrower_name="Filter Test User")
    client.patch(f"/loans/{loan['id']}", json={"status": "overdue"}, headers=AUTH)
    response = client.get("/loans", params={"status": "overdue"}, headers=AUTH)
    assert response.status_code == 200
    ids = [item["id"] for item in response.json()]
    assert loan["id"] in ids
    assert all(item["status"] == "overdue" for item in response.json())


def test_put_replaces_all_fields(client):
    loan = create(client)
    body = make_payload(item_name="Epson Projector X1", quantity=2, status="returned")
    response = client.put(f"/loans/{loan['id']}", json=body, headers=AUTH)
    assert response.status_code == 200
    assert response.json()["item_name"] == "Epson Projector X1"
    assert response.json()["status"] == "returned"


def test_put_requires_status(client):
    loan = create(client)
    response = client.put(f"/loans/{loan['id']}", json=make_payload(), headers=AUTH)
    assert response.status_code == 422


def test_patch_changes_only_sent_fields(client):
    loan = create(client)
    response = client.patch(f"/loans/{loan['id']}", json={"quantity": 3}, headers=AUTH)
    assert response.status_code == 200
    assert response.json()["quantity"] == 3
    assert response.json()["item_name"] == loan["item_name"]


def test_patch_rejects_empty_body_and_null(client):
    loan = create(client)
    assert client.patch(f"/loans/{loan['id']}", json={}, headers=AUTH).status_code == 422
    assert (
        client.patch(f"/loans/{loan['id']}", json={"quantity": None}, headers=AUTH).status_code
        == 422
    )


def test_patch_checks_merged_dates(client):
    loan = create(client)  # due in 7 days
    too_late = (date.today() + timedelta(days=60)).isoformat()
    response = client.patch(f"/loans/{loan['id']}", json={"due_date": too_late}, headers=AUTH)
    assert response.status_code == 422


def test_delete_then_404(client):
    loan = create(client)
    assert client.delete(f"/loans/{loan['id']}", headers=AUTH).status_code == 204
    assert client.get(f"/loans/{loan['id']}", headers=AUTH).status_code == 404
    assert client.delete(f"/loans/{loan['id']}", headers=AUTH).status_code == 404
