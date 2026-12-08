import pytest

import database.db as db

PROFILE = "/profile"


def get_body(response):
    return response.get_data(as_text=True)


# ------------------------------------------------------------------ #
# Access control                                                      #
# ------------------------------------------------------------------ #

def test_no_session_redirects_to_login(client):
    response = client.get(f"{PROFILE}?start_date=2026-01-01")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")


# ------------------------------------------------------------------ #
# Unfiltered and filtered rendering                                   #
# ------------------------------------------------------------------ #

def test_no_params_shows_all_expenses(logged_in_client, seed_expenses):
    response = logged_in_client.get(PROFILE)
    body = get_body(response)
    assert response.status_code == 200
    assert "₹75.00" in body
    assert "Showing" not in body


def test_blank_params_behave_as_unfiltered(logged_in_client, seed_expenses):
    response = logged_in_client.get(f"{PROFILE}?start_date=&end_date=")
    body = get_body(response)
    assert response.status_code == 200
    assert "₹75.00" in body
    assert "Showing" not in body


def test_both_bounds_are_inclusive(logged_in_client, seed_expenses):
    # 2026-01-15 (Transport) and 2026-01-31 (Bills) sit exactly on the bounds.
    response = logged_in_client.get(
        f"{PROFILE}?start_date=2026-01-15&end_date=2026-01-31"
    )
    body = get_body(response)
    assert response.status_code == 200
    assert "₹25.00" in body
    assert "2026-01-15" in body
    assert "2026-01-31" in body
    assert "2026-01-01" not in body  # Food, before the start bound
    assert "2026-02-01" not in body  # Shopping, after the end bound


def test_start_equal_to_end_is_allowed(logged_in_client, seed_expenses):
    response = logged_in_client.get(
        f"{PROFILE}?start_date=2026-02-01&end_date=2026-02-01"
    )
    body = get_body(response)
    assert response.status_code == 200
    assert "₹40.00" in body


def test_only_start_date_is_open_ended(logged_in_client, seed_expenses):
    response = logged_in_client.get(f"{PROFILE}?start_date=2026-02-01")
    body = get_body(response)
    assert response.status_code == 200
    assert "₹40.00" in body
    assert "Showing expenses from 2026-02-01" in body
    assert "2026-01-01" not in body


def test_only_end_date_is_open_ended(logged_in_client, seed_expenses):
    response = logged_in_client.get(f"{PROFILE}?end_date=2026-01-15")
    body = get_body(response)
    assert response.status_code == 200
    assert "₹15.00" in body  # Food 10.00 + Transport 5.00
    assert "Showing expenses up to 2026-01-15" in body
    assert "2026-01-31" not in body


def test_range_with_no_matches_shows_empty_message(logged_in_client, seed_expenses):
    response = logged_in_client.get(
        f"{PROFILE}?start_date=2025-01-01&end_date=2025-01-31"
    )
    body = get_body(response)
    assert response.status_code == 200
    assert "₹0.00" in body
    assert "No expenses in this date range." in body
    assert "No expenses yet." not in body


def test_no_expenses_at_all_shows_default_empty_message(
    logged_in_client, seed_expenses, demo_user_id
):
    conn = db.get_db()
    try:
        conn.execute("DELETE FROM expenses WHERE user_id = ?", (demo_user_id,))
        conn.commit()
    finally:
        conn.close()

    response = logged_in_client.get(PROFILE)
    body = get_body(response)
    assert response.status_code == 200
    assert "No expenses yet." in body


def test_filter_updates_header_total_and_list(logged_in_client, seed_expenses):
    response = logged_in_client.get(
        f"{PROFILE}?start_date=2026-01-01&end_date=2026-01-31"
    )
    body = get_body(response)
    assert "₹35.00" in body
    assert "Showing 2026-01-01 to 2026-01-31" in body
    assert "2026-02-01" not in body


def test_form_is_prefilled_with_applied_values(logged_in_client, seed_expenses):
    response = logged_in_client.get(
        f"{PROFILE}?start_date=2026-01-01&end_date=2026-01-31"
    )
    body = get_body(response)
    assert 'value="2026-01-01"' in body
    assert 'value="2026-01-31"' in body


def test_clear_link_points_to_profile(logged_in_client, seed_expenses):
    response = logged_in_client.get(f"{PROFILE}?start_date=2026-01-01")
    assert 'href="/profile"' in get_body(response)


# ------------------------------------------------------------------ #
# Invalid input returns 400                                           #
# ------------------------------------------------------------------ #

@pytest.mark.parametrize(
    "query",
    [
        "start_date=not-a-date",
        "start_date=2026-02-30",
        "start_date=20260101",
        "end_date=2026-1-5",
        "start_date=2026-01-01' OR '1'='1",
        "start_date=2026-02-01&end_date=2026-01-01",
    ],
)
def test_invalid_input_returns_400(logged_in_client, seed_expenses, query):
    response = logged_in_client.get(f"{PROFILE}?{query}")
    assert response.status_code == 400


# ------------------------------------------------------------------ #
# Database helpers                                                    #
# ------------------------------------------------------------------ #

def test_get_expenses_by_user_respects_bounds(demo_user_id, seed_expenses):
    rows = db.get_expenses_by_user(demo_user_id, "2026-01-15", "2026-01-31")
    assert [row["date"] for row in rows] == ["2026-01-31", "2026-01-15"]


def test_get_expenses_by_user_without_bounds_returns_all(demo_user_id, seed_expenses):
    assert len(db.get_expenses_by_user(demo_user_id)) == 4


def test_get_category_totals_respects_bounds(demo_user_id, seed_expenses):
    rows = db.get_category_totals(demo_user_id, "2026-01-15", "2026-01-31")
    assert {row["category"]: row["total"] for row in rows} == {
        "Transport": 5.00,
        "Bills": 20.00,
    }
