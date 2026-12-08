from datetime import date, timedelta

import pytest

import database.db as db


def _count_expenses(user_id):
    conn = db.get_db()
    try:
        return conn.execute(
            "SELECT COUNT(*) FROM expenses WHERE user_id = ?", (user_id,)
        ).fetchone()[0]
    finally:
        conn.close()


def _latest_expense(user_id):
    conn = db.get_db()
    try:
        return conn.execute(
            "SELECT user_id, amount, category, date, description FROM expenses "
            "WHERE user_id = ? ORDER BY id DESC LIMIT 1",
            (user_id,),
        ).fetchone()
    finally:
        conn.close()


def _valid_form(**overrides):
    form = {
        "amount": "42.50",
        "category": "Food",
        "date": date.today().isoformat(),
        "description": "Test lunch",
    }
    form.update(overrides)
    return form


# ------------------------------------------------------------------ #
# Auth                                                                #
# ------------------------------------------------------------------ #

def test_get_no_session_redirects_to_login(client):
    response = client.get("/expenses/add")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")


def test_post_no_session_redirects_and_inserts_nothing(client, demo_user_id):
    before = _count_expenses(demo_user_id)
    response = client.post("/expenses/add", data=_valid_form())
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")
    assert _count_expenses(demo_user_id) == before


# ------------------------------------------------------------------ #
# GET form                                                            #
# ------------------------------------------------------------------ #

def test_get_renders_form_for_logged_in_user(logged_in_client):
    response = logged_in_client.get("/expenses/add")
    assert response.status_code == 200
    body = response.get_data(as_text=True)
    assert 'action="/expenses/add"' in body
    assert "Save expense" in body
    assert "coming in Step 7" not in body


def test_get_lists_exactly_the_allowed_categories(logged_in_client):
    body = logged_in_client.get("/expenses/add").get_data(as_text=True)
    for category in ["Food", "Transport", "Bills", "Health",
                     "Entertainment", "Shopping", "Other"]:
        assert f'value="{category}"' in body


def test_get_prefills_date_with_today(logged_in_client):
    body = logged_in_client.get("/expenses/add").get_data(as_text=True)
    assert f'value="{date.today().isoformat()}"' in body


# ------------------------------------------------------------------ #
# Valid submit                                                        #
# ------------------------------------------------------------------ #

def test_valid_submit_inserts_and_redirects_to_profile(logged_in_client, demo_user_id):
    before = _count_expenses(demo_user_id)
    response = logged_in_client.post("/expenses/add", data=_valid_form())

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/profile")
    assert _count_expenses(demo_user_id) == before + 1

    row = _latest_expense(demo_user_id)
    assert row["amount"] == 42.5
    assert row["category"] == "Food"
    assert row["description"] == "Test lunch"


def test_blank_description_is_stored_as_null(logged_in_client, demo_user_id):
    logged_in_client.post("/expenses/add", data=_valid_form(description="   "))
    assert _latest_expense(demo_user_id)["description"] is None


def test_user_id_in_form_is_ignored(logged_in_client, demo_user_id):
    logged_in_client.post("/expenses/add", data=_valid_form(user_id="999"))
    assert _latest_expense(demo_user_id)["user_id"] == demo_user_id


def test_new_expense_is_included_by_date_filter_boundaries(logged_in_client):
    logged_in_client.post(
        "/expenses/add",
        data=_valid_form(date="2026-06-15", description="Boundary expense"),
    )
    body = logged_in_client.get(
        "/profile?start_date=2026-06-15&end_date=2026-06-15"
    ).get_data(as_text=True)
    assert "Boundary expense" in body


# ------------------------------------------------------------------ #
# Invalid input                                                       #
# ------------------------------------------------------------------ #

TOMORROW = (date.today() + timedelta(days=1)).isoformat()


@pytest.mark.parametrize(
    "overrides, message",
    [
        pytest.param({"amount": "0"}, "Enter an amount greater than zero.", id="zero"),
        pytest.param({"amount": "-5"}, "Enter an amount greater than zero.", id="negative"),
        pytest.param({"amount": "abc"}, "Enter an amount greater than zero.", id="not-a-number"),
        pytest.param({"amount": "1.005"}, "Enter an amount greater than zero.", id="three-decimals"),
        pytest.param({"amount": ""}, "Enter an amount greater than zero.", id="blank-amount"),
        pytest.param({"amount": "1000001"}, "Amount must be 1,000,000 or less.", id="over-cap"),
        pytest.param({"category": "Hacked"}, "Choose a valid category.", id="bad-category"),
        pytest.param({"date": "2026-13-01"}, "Enter a valid date that is not in the future.", id="bad-month"),
        pytest.param({"date": "not-a-date"}, "Enter a valid date that is not in the future.", id="not-a-date"),
        pytest.param({"date": TOMORROW}, "Enter a valid date that is not in the future.", id="future-date"),
        pytest.param({"description": "x" * 201}, "Description must be 200 characters or fewer.", id="long-description"),
    ],
)
def test_invalid_input_returns_400_and_inserts_nothing(
    logged_in_client, demo_user_id, overrides, message
):
    before = _count_expenses(demo_user_id)
    response = logged_in_client.post("/expenses/add", data=_valid_form(**overrides))

    assert response.status_code == 400
    assert message in response.get_data(as_text=True)
    assert _count_expenses(demo_user_id) == before


def test_invalid_submit_keeps_entered_values(logged_in_client):
    response = logged_in_client.post(
        "/expenses/add",
        data=_valid_form(amount="-5", description="keep me"),
    )
    body = response.get_data(as_text=True)
    assert response.status_code == 400
    assert 'value="-5"' in body
    assert 'value="keep me"' in body


# ------------------------------------------------------------------ #
# Output safety                                                       #
# ------------------------------------------------------------------ #

def test_description_is_escaped_on_profile(logged_in_client):
    logged_in_client.post(
        "/expenses/add",
        data=_valid_form(description="<script>alert(1)</script>"),
    )
    body = logged_in_client.get("/profile").get_data(as_text=True)
    assert "<script>alert(1)</script>" not in body
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in body
