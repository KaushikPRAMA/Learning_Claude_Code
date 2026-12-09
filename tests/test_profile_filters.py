import pytest

import database.db as db

# ---- Helpers ----

EIGHT_ROWS = [
    (10.00, "Food", "2026-01-01", "Row one"),
    (20.00, "Food", "2026-01-02", "Row two"),
    (30.00, "Transport", "2026-01-03", "Row three"),
    (40.00, "Bills", "2026-01-04", "Row four"),
    (50.00, "Health", "2026-01-05", "Row five"),
    (60.00, "Shopping", "2026-01-06", "Row six"),
    (70.00, "Other", "2026-01-07", "Row seven"),
    (80.00, "Food", "2026-01-08", "Row eight"),
]  # total 360.00


def _listed_rows(body):
    """Count expense rows rendered in the table (one Edit link per row)."""
    return body.count('class="btn-ghost">Edit</a>')


@pytest.fixture
def eight_expenses(seed_expenses):
    seed_expenses(EIGHT_ROWS)


# ---- Row limit defaults and options ----

def test_default_lists_five_rows_but_totals_cover_all(logged_in_client, eight_expenses):
    body = logged_in_client.get("/profile").get_data(as_text=True)
    assert _listed_rows(body) == 5
    assert "₹360.00" in body
    assert "5 of 8 expenses listed." in body


@pytest.mark.parametrize(
    "limit, expected_rows",
    [
        pytest.param("5", 5, id="five"),
        pytest.param("10", 8, id="ten-but-only-8-match"),
        pytest.param("20", 8, id="twenty"),
        pytest.param("all", 8, id="all"),
    ],
)
def test_dropdown_limit_options(logged_in_client, eight_expenses, limit, expected_rows):
    body = logged_in_client.get(f"/profile?limit={limit}").get_data(as_text=True)
    assert _listed_rows(body) == expected_rows


def test_custom_number_overrides_dropdown(logged_in_client, eight_expenses):
    body = logged_in_client.get("/profile?limit=all&custom_limit=3").get_data(as_text=True)
    assert _listed_rows(body) == 3
    assert "3 of 8 expenses listed." in body


def test_all_option_hides_the_listed_count_note(logged_in_client, eight_expenses):
    body = logged_in_client.get("/profile?limit=all").get_data(as_text=True)
    assert "expenses listed." not in body


def test_limit_shows_newest_rows_first(logged_in_client, eight_expenses):
    body = logged_in_client.get("/profile?limit=5").get_data(as_text=True)
    assert "Row eight" in body
    # Newest five are eight, seven, six, five, four; "Row three" is the first excluded.
    assert "Row four" in body
    assert "Row three" not in body


def test_stat_tile_counts_all_matching_expenses(logged_in_client, eight_expenses):
    body = logged_in_client.get("/profile").get_data(as_text=True)
    assert '<span class="dash-stat-value">8</span>' in body


# ---- Category filter ----

def test_category_filter_limits_rows_and_totals(logged_in_client, eight_expenses):
    body = logged_in_client.get("/profile?category=Food&limit=all").get_data(as_text=True)
    assert _listed_rows(body) == 3
    # Food rows: 10 + 20 + 80 = 110.
    assert "₹110.00" in body
    assert "Row three" not in body


def test_category_filter_with_no_matches_shows_filter_message(logged_in_client, eight_expenses):
    body = logged_in_client.get("/profile?category=Entertainment").get_data(as_text=True)
    assert "No expenses match these filters." in body
    assert "No expenses yet." not in body


def test_category_select_keeps_chosen_value(logged_in_client, eight_expenses):
    body = logged_in_client.get("/profile?category=Bills").get_data(as_text=True)
    assert '<option value="Bills" selected>' in body


# ---- Amount filter ----

def test_min_and_max_amount_are_inclusive(logged_in_client, eight_expenses):
    body = logged_in_client.get(
        "/profile?min_amount=30&max_amount=50&limit=all"
    ).get_data(as_text=True)
    # 30, 40 and 50 match: 120 total.
    assert _listed_rows(body) == 3
    assert "₹120.00" in body


def test_min_only_is_open_ended(logged_in_client, eight_expenses):
    body = logged_in_client.get("/profile?min_amount=70&limit=all").get_data(as_text=True)
    assert _listed_rows(body) == 2


def test_max_only_is_open_ended(logged_in_client, eight_expenses):
    body = logged_in_client.get("/profile?max_amount=20&limit=all").get_data(as_text=True)
    assert _listed_rows(body) == 2


def test_zero_min_amount_is_applied_not_ignored(logged_in_client, eight_expenses):
    body = logged_in_client.get("/profile?min_amount=0&limit=all").get_data(as_text=True)
    assert _listed_rows(body) == 8


def test_amount_inputs_keep_entered_values(logged_in_client, eight_expenses):
    body = logged_in_client.get("/profile?min_amount=30&max_amount=50").get_data(as_text=True)
    assert 'name="min_amount" value="30"' in body
    assert 'name="max_amount" value="50"' in body


def test_amount_filter_with_no_matches_shows_filter_message(logged_in_client, eight_expenses):
    body = logged_in_client.get("/profile?min_amount=900").get_data(as_text=True)
    assert "No expenses match these filters." in body


# ---- Combined filters ----

def test_all_filters_combine(logged_in_client, eight_expenses):
    url = (
        "/profile?start_date=2026-01-02&end_date=2026-01-08"
        "&category=Food&min_amount=15&max_amount=100&limit=all"
    )
    body = logged_in_client.get(url).get_data(as_text=True)
    # Food between 15 and 100 within the dates: 20 and 80 = 100.
    assert _listed_rows(body) == 2
    assert "₹100.00" in body


def test_date_filter_still_works_from_the_same_form(logged_in_client, eight_expenses):
    body = logged_in_client.get("/profile?start_date=2026-01-06&end_date=2026-01-08").get_data(as_text=True)
    assert _listed_rows(body) == 3
    assert "Showing 2026-01-06 to 2026-01-08" in body


# ---- Invalid input ----

@pytest.mark.parametrize(
    "query",
    [
        pytest.param("category=Hacked", id="bad-category"),
        pytest.param("min_amount=-5", id="negative-min"),
        pytest.param("max_amount=abc", id="non-number-max"),
        pytest.param("min_amount=1.005", id="three-decimals"),
        pytest.param("min_amount=50&max_amount=10", id="min-above-max"),
        pytest.param("limit=7", id="unsupported-dropdown"),
        pytest.param("custom_limit=0", id="custom-zero"),
        pytest.param("custom_limit=abc", id="custom-non-number"),
        pytest.param("custom_limit=1001", id="custom-over-max"),
    ],
)
def test_invalid_filter_input_returns_400(logged_in_client, eight_expenses, query):
    assert logged_in_client.get(f"/profile?{query}").status_code == 400


# ---- Access ----

def test_filters_require_login(client, eight_expenses):
    response = client.get("/profile?category=Food&limit=all")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")


# ---- DB helper contract ----

def test_helpers_apply_category_and_amount_filters(demo_user_id, eight_expenses):
    rows = db.get_expenses_by_user(demo_user_id, None, None, "Food", 15.0, 100.0)
    assert [row["description"] for row in rows] == ["Row eight", "Row two"]
    totals = db.get_category_totals(demo_user_id, None, None, "Food")
    assert [(row["category"], row["total"]) for row in totals] == [("Food", 110.0)]
