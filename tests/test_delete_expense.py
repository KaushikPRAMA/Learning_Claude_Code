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


@pytest.fixture
def other_user_expense():
    email = f"other-{uuid.uuid4().hex}@spendly.test"
    user_id = db.create_user("Other User", email, "pw-other")
    expense_id = db.insert_expense(user_id, 9.99, "Food", PAST_DATE, "Theirs")
    return user_id, expense_id


# ---- Auth ----

def test_post_no_session_redirects_and_deletes_nothing(client, seed_expenses, demo_user_id):
    expense_id = _id_for("Lunch", demo_user_id)
    before = _row(expense_id)
    response = client.post(f"/expenses/{expense_id}/delete")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")
    assert _row(expense_id) == before


def test_post_no_session_missing_id_still_redirects(client):
    response = client.post("/expenses/999999/delete")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")


# ---- Method ----

def test_get_returns_405_and_deletes_nothing(logged_in_client, seed_expenses, demo_user_id):
    expense_id = _id_for("Lunch", demo_user_id)
    before = _row(expense_id)
    response = logged_in_client.get(f"/expenses/{expense_id}/delete")
    assert response.status_code == 405
    assert "coming in Step 9" not in response.get_data(as_text=True)
    assert _row(expense_id) == before


# ---- POST success ----

def test_owner_post_deletes_and_redirects_to_profile(logged_in_client, seed_expenses, demo_user_id):
    expense_id = _id_for("Lunch", demo_user_id)
    response = logged_in_client.post(f"/expenses/{expense_id}/delete")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/profile")
    assert _row(expense_id) is None


def test_deleted_expense_absent_from_profile(logged_in_client, seed_expenses, demo_user_id):
    seed_expenses([(10.00, "Food", PAST_DATE, "Delete me")])
    expense_id = _id_for("Delete me", demo_user_id)
    logged_in_client.post(f"/expenses/{expense_id}/delete")
    body = logged_in_client.get("/profile").get_data(as_text=True)
    assert "Delete me" not in body


def test_profile_total_count_and_categories_after_delete(logged_in_client, seed_expenses, demo_user_id):
    seed_expenses([
        (10.00, "Food", PAST_DATE, "Keep food"),
        (5.00, "Transport", PAST_DATE, "Delete bus"),
    ])
    expense_id = _id_for("Delete bus", demo_user_id)
    logged_in_client.post(f"/expenses/{expense_id}/delete")
    body = logged_in_client.get("/profile").get_data(as_text=True)
    # Header total drops from 15.00 to 10.00. The category filter dropdown always
    # lists every category, so check the table and breakdown, not the page text.
    assert "₹10.00" in body
    assert "Delete bus" not in body
    assert '<span class="category-pill">Transport</span>' not in body
    assert '<span class="category-pill">Food</span>' in body


# ---- POST 404 ----

def test_missing_id_404(logged_in_client):
    response = logged_in_client.post("/expenses/999999/delete")
    assert response.status_code == 404


def test_foreign_id_404_and_owner_row_kept(logged_in_client, other_user_expense):
    _, foreign_id = other_user_expense
    before = _row(foreign_id)
    response = logged_in_client.post(f"/expenses/{foreign_id}/delete")
    assert response.status_code == 404
    assert _row(foreign_id) == before


def test_user_id_in_form_cannot_delete_foreign(logged_in_client, other_user_expense, demo_user_id):
    _, foreign_id = other_user_expense
    before = _row(foreign_id)
    response = logged_in_client.post(
        f"/expenses/{foreign_id}/delete", data={"user_id": str(demo_user_id)}
    )
    assert response.status_code == 404
    assert _row(foreign_id) == before


# ---- Profile markup ----

def test_row_has_delete_form_next_to_edit(logged_in_client, seed_expenses, demo_user_id):
    expense_id = _id_for("Lunch", demo_user_id)
    body = logged_in_client.get("/profile").get_data(as_text=True)
    assert f'action="/expenses/{expense_id}/delete"' in body
    assert 'method="post"' in body
    assert f'href="/expenses/{expense_id}/edit"' in body
    assert ">Delete</button>" in body


# ---- Date filter interaction ----

def test_delete_inside_date_filter_disappears(logged_in_client, seed_expenses, demo_user_id):
    seed_expenses([(5.00, "Transport", "2026-01-15", "Filter delete")])
    expense_id = _id_for("Filter delete", demo_user_id)
    jan = "/profile?start_date=2026-01-01&end_date=2026-01-31"
    assert "Filter delete" in logged_in_client.get(jan).get_data(as_text=True)

    logged_in_client.post(f"/expenses/{expense_id}/delete")
    assert "Filter delete" not in logged_in_client.get(jan).get_data(as_text=True)


# ---- DB helper contract ----

@pytest.mark.parametrize(
    "owner, expected_rows",
    [
        pytest.param("owned", 1, id="owned-returns-1"),
        pytest.param("foreign", 0, id="foreign-returns-0"),
        pytest.param("missing", 0, id="missing-returns-0"),
    ],
)
def test_db_delete_expense_rowcount(demo_user_id, other_user_expense, seed_expenses, owner, expected_rows):
    seed_expenses([(10.00, "Food", PAST_DATE, "Helper row")])
    own_id = _id_for("Helper row", demo_user_id)
    other_user_id, foreign_id = other_user_expense
    target, caller = {
        "owned": (own_id, demo_user_id),
        "foreign": (foreign_id, demo_user_id),
        "missing": (999999, demo_user_id),
    }[owner]
    assert db.delete_expense(target, caller) == expected_rows
    if owner == "owned":
        assert _row(own_id) is None
    else:
        assert _row(foreign_id) is not None
