import re
import uuid

import pytest

import database.db as db

# ---- Helpers ----

PAST_DATE = "2026-01-10"


def _row(expense_id):
    conn = db.get_db()
    try:
        row = conn.execute(
            "SELECT id, user_id, amount, category, date, description "
            "FROM expenses WHERE id = ?",
            (expense_id,),
        ).fetchone()
        return tuple(row) if row else None
    finally:
        conn.close()


def _id_for(description, user_id):
    conn = db.get_db()
    try:
        return conn.execute(
            "SELECT id FROM expenses WHERE description = ? AND user_id = ?",
            (description, user_id),
        ).fetchone()["id"]
    finally:
        conn.close()


def _valid_form(**overrides):
    form = {
        "amount": "42.50",
        "category": "Transport",
        "date": PAST_DATE,
        "description": "Edited note",
    }
    form.update(overrides)
    return form


@pytest.fixture
def other_user_expense():
    email = f"other-{uuid.uuid4().hex}@spendly.test"
    user_id = db.create_user("Other User", email, "pw-other")
    expense_id = db.insert_expense(user_id, 9.99, "Food", PAST_DATE, "Theirs")
    return user_id, expense_id


# ---- Auth ----

def test_get_no_session_redirects_to_login(client, seed_expenses, demo_user_id):
    expense_id = _id_for("Lunch", demo_user_id)
    response = client.get(f"/expenses/{expense_id}/edit")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")


def test_post_no_session_redirects_and_changes_nothing(client, seed_expenses, demo_user_id):
    expense_id = _id_for("Lunch", demo_user_id)
    before = _row(expense_id)
    response = client.post(f"/expenses/{expense_id}/edit", data=_valid_form())
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")
    assert _row(expense_id) == before


# ---- GET ----

def test_get_owned_renders_edit_form(logged_in_client, seed_expenses, demo_user_id):
    expense_id = _id_for("Lunch", demo_user_id)
    response = logged_in_client.get(f"/expenses/{expense_id}/edit")
    body = response.get_data(as_text=True)
    assert response.status_code == 200
    assert f'action="/expenses/{expense_id}/edit"' in body
    assert "Save changes" in body
    assert "coming in Step 8" not in body


def test_get_prefills_stored_values(logged_in_client, seed_expenses, demo_user_id):
    expense_id = _id_for("Lunch", demo_user_id)
    body = logged_in_client.get(f"/expenses/{expense_id}/edit").get_data(as_text=True)
    assert 'value="10.00"' in body
    assert 'value="2026-01-01"' in body
    assert 'value="Lunch"' in body
    assert re.search(r'<option value="Food"\s+selected>', body)


def test_get_null_description_renders_empty(logged_in_client, seed_expenses, demo_user_id):
    seed_expenses([(12.00, "Food", PAST_DATE, None)])
    expense_id = _id_for_null(demo_user_id)
    body = logged_in_client.get(f"/expenses/{expense_id}/edit").get_data(as_text=True)
    assert "None" not in body
    assert 'name="description"' in body


def _id_for_null(user_id):
    conn = db.get_db()
    try:
        return conn.execute(
            "SELECT id FROM expenses WHERE description IS NULL AND user_id = ?",
            (user_id,),
        ).fetchone()["id"]
    finally:
        conn.close()


def test_get_category_options_exact_and_selected(logged_in_client, seed_expenses, demo_user_id):
    expense_id = _id_for("Bus", demo_user_id)
    body = logged_in_client.get(f"/expenses/{expense_id}/edit").get_data(as_text=True)
    values = [v for v in re.findall(r'<option value="([^"]*)"', body) if v]
    assert values == ["Food", "Transport", "Bills", "Health", "Entertainment", "Shopping", "Other"]
    assert re.search(r'<option value="Transport"\s+selected>', body)


def test_get_missing_id_404(logged_in_client):
    assert logged_in_client.get("/expenses/999999/edit").status_code == 404


def test_post_missing_id_404(logged_in_client):
    response = logged_in_client.post("/expenses/999999/edit", data=_valid_form())
    assert response.status_code == 404


@pytest.mark.parametrize("method", ["get", "post"])
def test_foreign_expense_404_and_unchanged(logged_in_client, other_user_expense, method):
    _, foreign_id = other_user_expense
    before = _row(foreign_id)
    if method == "get":
        response = logged_in_client.get(f"/expenses/{foreign_id}/edit")
    else:
        response = logged_in_client.post(f"/expenses/{foreign_id}/edit", data=_valid_form())
    assert response.status_code == 404
    assert _row(foreign_id) == before


# ---- POST success ----

def test_valid_post_updates_and_redirects(logged_in_client, seed_expenses, demo_user_id):
    expense_id = _id_for("Lunch", demo_user_id)
    response = logged_in_client.post(f"/expenses/{expense_id}/edit", data=_valid_form())
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/profile")
    assert _row(expense_id) == (expense_id, demo_user_id, 42.5, "Transport", PAST_DATE, "Edited note")


def test_profile_reflects_edit(logged_in_client, seed_expenses, demo_user_id):
    expense_id = _id_for("Lunch", demo_user_id)
    logged_in_client.post(f"/expenses/{expense_id}/edit", data=_valid_form(amount="42.50"))
    body = logged_in_client.get("/profile").get_data(as_text=True)
    # Seeded total was 75.00; Lunch 10.00 -> 42.50 gives 107.50.
    assert "107.50" in body
    assert "Edited note" in body


def test_blank_description_stores_null_and_profile_shows_dash(logged_in_client, seed_expenses, demo_user_id):
    expense_id = _id_for("Lunch", demo_user_id)
    response = logged_in_client.post(
        f"/expenses/{expense_id}/edit", data=_valid_form(description="   ")
    )
    assert response.status_code == 302
    assert _row(expense_id)[5] is None
    body = logged_in_client.get("/profile").get_data(as_text=True)
    assert "—" in body


def test_user_id_in_form_is_ignored(logged_in_client, other_user_expense, seed_expenses, demo_user_id):
    other_id, _ = other_user_expense
    expense_id = _id_for("Lunch", demo_user_id)
    logged_in_client.post(
        f"/expenses/{expense_id}/edit", data=_valid_form(user_id=str(other_id))
    )
    assert _row(expense_id)[1] == demo_user_id


def test_description_is_escaped_on_edit_and_profile(logged_in_client, seed_expenses, demo_user_id):
    expense_id = _id_for("Lunch", demo_user_id)
    payload = "<script>alert(1)</script>"
    logged_in_client.post(f"/expenses/{expense_id}/edit", data=_valid_form(description=payload))
    profile_body = logged_in_client.get("/profile").get_data(as_text=True)
    assert payload not in profile_body
    assert "&lt;script&gt;" in profile_body
    edit_body = logged_in_client.get(f"/expenses/{expense_id}/edit").get_data(as_text=True)
    assert payload not in edit_body


# ---- POST validation ----

@pytest.mark.parametrize(
    "overrides, message",
    [
        pytest.param({"amount": "0"}, "Enter an amount greater than zero.", id="zero-amount"),
        pytest.param({"amount": "-5"}, "Enter an amount greater than zero.", id="negative-amount"),
        pytest.param({"amount": "abc"}, "Enter an amount greater than zero.", id="non-number"),
        pytest.param({"amount": "1.005"}, "Enter an amount greater than zero.", id="three-decimals"),
        pytest.param({"amount": "1000001"}, "Amount must be 1,000,000 or less.", id="too-large"),
        pytest.param({"category": "Hacked"}, "Choose a valid category.", id="bad-category"),
        pytest.param({"date": "2026-13-01"}, "Enter a valid date that is not in the future.", id="bad-month"),
        pytest.param({"date": "not-a-date"}, "Enter a valid date that is not in the future.", id="garbage-date"),
        pytest.param({"date": "2999-01-01"}, "Enter a valid date that is not in the future.", id="future-date"),
        pytest.param(
            {"description": "x" * 201},
            "Description must be 200 characters or fewer.",
            id="long-description",
        ),
    ],
)
def test_invalid_input_returns_400_and_changes_nothing(
    logged_in_client, seed_expenses, demo_user_id, overrides, message
):
    expense_id = _id_for("Lunch", demo_user_id)
    before = _row(expense_id)
    response = logged_in_client.post(
        f"/expenses/{expense_id}/edit", data=_valid_form(**overrides)
    )
    assert response.status_code == 400
    assert message in response.get_data(as_text=True)
    assert _row(expense_id) == before


def test_invalid_submit_keeps_values_and_action(logged_in_client, seed_expenses, demo_user_id):
    expense_id = _id_for("Lunch", demo_user_id)
    response = logged_in_client.post(
        f"/expenses/{expense_id}/edit",
        data=_valid_form(amount="-5", description="keep me"),
    )
    body = response.get_data(as_text=True)
    assert response.status_code == 400
    assert 'value="-5"' in body
    assert 'value="keep me"' in body
    assert f'action="/expenses/{expense_id}/edit"' in body


def test_unchanged_future_date_is_rejected(logged_in_client, seed_expenses, demo_user_id):
    seed_expenses([(12.00, "Food", "2999-01-01", "Future")])
    expense_id = _id_for("Future", demo_user_id)
    before = _row(expense_id)
    response = logged_in_client.post(
        f"/expenses/{expense_id}/edit",
        data=_valid_form(date="2999-01-01", description="Future"),
    )
    assert response.status_code == 400
    assert _row(expense_id) == before


# ---- Date filter interaction ----

def test_edit_moves_expense_in_and_out_of_filter(logged_in_client, seed_expenses, demo_user_id):
    expense_id = _id_for("Bus", demo_user_id)  # 2026-01-15
    jan = "/profile?start_date=2026-01-01&end_date=2026-01-31"
    mar = "/profile?start_date=2026-03-01&end_date=2026-03-31"
    assert "Bus" in logged_in_client.get(jan).get_data(as_text=True)

    logged_in_client.post(
        f"/expenses/{expense_id}/edit",
        data=_valid_form(date="2026-03-05", description="Bus"),
    )
    assert "Bus" not in logged_in_client.get(jan).get_data(as_text=True)
    assert "Bus" in logged_in_client.get(mar).get_data(as_text=True)
