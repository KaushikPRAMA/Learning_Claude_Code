import os
import tempfile

import pytest

import database.db as db

# Point the database at a throwaway file BEFORE app is imported. app.py runs
# init_db() and seed_db() at import time, so this keeps tests away from the
# real expense_tracker.db.
db.DB_PATH = os.path.join(tempfile.mkdtemp(), "test_expense_tracker.db")

from app import app as flask_app  # noqa: E402

DEMO_EMAIL = "demo@spendly.com"


@pytest.fixture
def app():
    flask_app.config.update(TESTING=True)
    yield flask_app


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def demo_user_id():
    conn = db.get_db()
    try:
        row = conn.execute(
            "SELECT id FROM users WHERE email = ?", (DEMO_EMAIL,)
        ).fetchone()
        return row["id"]
    finally:
        conn.close()


@pytest.fixture
def seed_expenses(demo_user_id):
    """Replace the demo user's expenses with known rows.

    Each row is (amount, category, date, description). Dates are fixed so
    tests do not depend on the seed data, which uses today's date.
    """

    def _seed(rows):
        conn = db.get_db()
        try:
            conn.execute("DELETE FROM expenses WHERE user_id = ?", (demo_user_id,))
            conn.executemany(
                "INSERT INTO expenses (user_id, amount, category, date, description) "
                "VALUES (?, ?, ?, ?, ?)",
                [
                    (demo_user_id, amount, category, day, description)
                    for amount, category, day, description in rows
                ],
            )
            conn.commit()
        finally:
            conn.close()

    _seed([
        (10.00, "Food", "2026-01-01", "Lunch"),
        (5.00, "Transport", "2026-01-15", "Bus"),
        (20.00, "Bills", "2026-01-31", "Electricity"),
        (40.00, "Shopping", "2026-02-01", "Clothes"),
    ])
    return _seed


@pytest.fixture
def logged_in_client(client, demo_user_id):
    with client.session_transaction() as sess:
        sess["user_id"] = demo_user_id
    return client
