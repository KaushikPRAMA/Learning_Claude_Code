import os
import sqlite3
from datetime import date

from werkzeug.security import generate_password_hash

DB_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "expense_tracker.db",
)


def get_db():
    """Return a SQLite connection with dict-like rows and foreign keys enabled."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    """Create all tables if they do not already exist. Safe to call repeatedly."""
    conn = get_db()
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                name          TEXT NOT NULL,
                email         TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                created_at    TEXT DEFAULT (datetime('now'))
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS expenses (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id     INTEGER NOT NULL REFERENCES users(id),
                amount      REAL NOT NULL,
                category    TEXT NOT NULL,
                date        TEXT NOT NULL,
                description TEXT,
                created_at  TEXT DEFAULT (datetime('now'))
            )
            """
        )
        conn.commit()
    finally:
        conn.close()


def create_user(name, email, password):
    """Insert a new user with a hashed password and return the new user id.

    Raises sqlite3.IntegrityError if the email is already registered.
    """
    conn = get_db()
    try:
        cursor = conn.execute(
            "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
            (name, email, generate_password_hash(password)),
        )
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()


def get_user_by_email(email):
    """Return the user row matching email (case-insensitive), or None."""
    conn = get_db()
    try:
        return conn.execute(
            "SELECT id, name, email, password_hash FROM users "
            "WHERE LOWER(email) = LOWER(?)",
            (email,),
        ).fetchone()
    finally:
        conn.close()


def seed_db():
    """Insert a demo user and 8 sample expenses, only if the users table is empty."""
    conn = get_db()
    try:
        count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        if count > 0:
            return

        cursor = conn.execute(
            "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
            ("Demo User", "demo@spendly.com", generate_password_hash("demo123")),
        )
        user_id = cursor.lastrowid

        # (category, amount, day of current month, description)
        samples = [
            ("Food", 12.50, 2, "Lunch at cafe"),
            ("Transport", 3.20, 4, "Bus fare"),
            ("Bills", 60.00, 6, "Electricity bill"),
            ("Health", 25.75, 9, "Pharmacy"),
            ("Entertainment", 15.99, 12, "Streaming subscription"),
            ("Shopping", 45.00, 15, "Clothing"),
            ("Other", 8.40, 18, "Stationery"),
            ("Food", 22.30, 21, "Groceries"),
        ]
        today = date.today()
        rows = [
            (user_id, amount, category, today.replace(day=day).isoformat(), description)
            for category, amount, day, description in samples
        ]
        conn.executemany(
            "INSERT INTO expenses (user_id, amount, category, date, description) "
            "VALUES (?, ?, ?, ?, ?)",
            rows,
        )
        conn.commit()
    finally:
        conn.close()


def get_user_by_id(user_id):
    """Return the user row for user_id (id, name, email), or None."""
    conn = get_db()
    try:
        return conn.execute(
            "SELECT id, name, email FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
    finally:
        conn.close()


def _expense_filters(user_id, start_date, end_date, category, min_amount, max_amount):
    """Return (where_sql, params) for the profile filters.

    Every optional filter is a `? IS NULL OR ...` pair, so passing None leaves
    that filter off. Bounds are inclusive.
    """
    where_sql = (
        "WHERE user_id = ? "
        "AND (? IS NULL OR date >= ?) "
        "AND (? IS NULL OR date <= ?) "
        "AND (? IS NULL OR category = ?) "
        "AND (? IS NULL OR amount >= ?) "
        "AND (? IS NULL OR amount <= ?) "
    )
    params = (
        user_id,
        start_date, start_date,
        end_date, end_date,
        category, category,
        min_amount, min_amount,
        max_amount, max_amount,
    )
    return where_sql, params


def get_expenses_by_user(
    user_id, start_date=None, end_date=None, category=None, min_amount=None, max_amount=None
):
    """Return every expense for user_id that matches the filters, newest first.

    Filters are optional; None leaves that filter off. The caller decides how
    many rows to show.
    """
    where_sql, params = _expense_filters(
        user_id, start_date, end_date, category, min_amount, max_amount
    )
    conn = get_db()
    try:
        return conn.execute(
            "SELECT id, amount, category, date, description FROM expenses "
            + where_sql
            + "ORDER BY date DESC, id DESC",
            params,
        ).fetchall()
    finally:
        conn.close()


def insert_expense(user_id, amount, category, date, description):
    """Insert one expense for user_id and return the new expense id."""
    conn = get_db()
    try:
        cursor = conn.execute(
            "INSERT INTO expenses (user_id, amount, category, date, description) "
            "VALUES (?, ?, ?, ?, ?)",
            (user_id, amount, category, date, description),
        )
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()


def get_category_totals(
    user_id, start_date=None, end_date=None, category=None, min_amount=None, max_amount=None
):
    """Return per-category totals for user_id over the matching expenses, largest first.

    Filters are optional; None leaves that filter off.
    """
    where_sql, params = _expense_filters(
        user_id, start_date, end_date, category, min_amount, max_amount
    )
    conn = get_db()
    try:
        return conn.execute(
            "SELECT category, SUM(amount) AS total, COUNT(*) AS count "
            "FROM expenses "
            + where_sql
            + "GROUP BY category ORDER BY total DESC",
            params,
        ).fetchall()
    finally:
        conn.close()


def get_expense_by_id(expense_id, user_id):
    """Return the expense row for expense_id if it belongs to user_id, else None."""
    conn = get_db()
    try:
        return conn.execute(
            "SELECT id, amount, category, date, description FROM expenses "
            "WHERE id = ? AND user_id = ?",
            (expense_id, user_id),
        ).fetchone()
    finally:
        conn.close()


def update_expense(expense_id, user_id, amount, category, date, description):
    """Update one expense owned by user_id.

    Returns the number of rows changed (0 if the id is missing or not owned).
    """
    conn = get_db()
    try:
        cursor = conn.execute(
            "UPDATE expenses SET amount = ?, category = ?, date = ?, description = ? "
            "WHERE id = ? AND user_id = ?",
            (amount, category, date, description, expense_id, user_id),
        )
        conn.commit()
        return cursor.rowcount
    finally:
        conn.close()


def delete_expense(expense_id, user_id):
    """Delete one expense owned by user_id.

    Returns the number of rows deleted (0 if the id is missing or not owned).
    """
    conn = get_db()
    try:
        cursor = conn.execute(
            "DELETE FROM expenses WHERE id = ? AND user_id = ?",
            (expense_id, user_id),
        )
        conn.commit()
        return cursor.rowcount
    finally:
        conn.close()
