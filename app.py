import re
import sqlite3
from datetime import date
from decimal import Decimal

from flask import (
    Flask,
    abort,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

from database.db import (
    create_user,
    delete_expense as delete_expense_row,
    get_category_totals,
    get_db,
    get_expense_by_id,
    get_expenses_by_user,
    get_user_by_email,
    get_user_by_id,
    init_db,
    insert_expense,
    seed_db,
    update_expense,
)

app = Flask(__name__)
app.secret_key = "dev-secret-change-me"

# Used when the email is unknown so login takes the same time as a real check.
DUMMY_HASH = generate_password_hash("unused-dummy-password")

with app.app_context():
    init_db()
    seed_db()


# ------------------------------------------------------------------ #
# Routes                                                              #
# ------------------------------------------------------------------ #

@app.route("/")
def landing():
    return render_template("landing.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if session.get("user_id") is not None:
        return redirect(url_for("profile"))
    if request.method == "GET":
        return render_template("register.html")
    if request.method != "POST":
        abort(405)

    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip()
    password = request.form.get("password", "")
    confirm_password = request.form.get("confirm_password", "")

    if not name or not email or not password or not confirm_password:
        flash("All fields are required.")
        return render_template("register.html", name=name, email=email), 400

    if password != confirm_password:
        flash("Passwords do not match.")
        return render_template("register.html", name=name, email=email), 400

    try:
        create_user(name, email, password)
    except sqlite3.IntegrityError:
        flash("Email already registered.")
        return render_template("register.html", name=name, email=email), 400

    flash("Account created. Please sign in.")
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("user_id") is not None:
        return redirect(url_for("profile"))
    if request.method == "GET":
        return render_template("login.html")

    email = request.form.get("email", "").strip()
    password = request.form.get("password", "")

    if not email or not password:
        return render_template(
            "login.html", error="Email and password are required.", email=email
        ), 400

    try:
        user = get_user_by_email(email)
    except sqlite3.Error:
        return redirect(url_for("landing"))

    hash_to_check = user["password_hash"] if user else DUMMY_HASH
    password_ok = check_password_hash(hash_to_check, password)

    if user is None or not password_ok:
        return render_template(
            "login.html", error="Invalid email or password.", email=email
        ), 400

    session.clear()
    session["user_id"] = user["id"]
    return redirect(url_for("profile"))


@app.route("/terms")
def terms():
    return render_template("terms.html")


@app.route("/privacy")
def privacy():
    return render_template("privacy.html")


# ------------------------------------------------------------------ #
# Placeholder routes — students will implement these                  #
# ------------------------------------------------------------------ #

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("landing"))


# Share of total spending (in %) at which each category gets a tip.
ADVICE_RULES = {
    "Bills": (35, "Bills take most of your budget. Check for cheaper plans when they renew."),
    "Food": (30, "Food is a large share of your spending. Cooking at home a few more days a week can cut this."),
    "Shopping": (20, "Shopping takes a big share. Try waiting 48 hours before non-essential purchases."),
    "Health": (20, "Health spending is high. Ask whether a generic medicine or preventive care could lower costs."),
    "Entertainment": (15, "Entertainment is adding up. Cancel subscriptions you rarely use."),
    "Transport": (15, "Transport costs are high. A monthly transit pass or shared rides can reduce them."),
    "Other": (15, "Miscellaneous spending is high. Track small purchases for a month to find patterns."),
}


def build_advice(breakdown, total):
    """Return up to 3 spending tips based on each category's share of total."""
    if not breakdown or total <= 0:
        return ["Add some expenses to get personalised tips."]

    tips = []
    for row in breakdown:
        rule = ADVICE_RULES.get(row["category"])
        if rule and row["percent"] >= rule[0]:
            tips.append(rule[1])
    if not tips:
        return ["Your spending is well spread across categories. Keep tracking regularly."]
    return tips[:3]


def read_date_arg(name):
    """Return a validated YYYY-MM-DD query arg, or None if it is absent or blank.

    Aborts with 400 for any value that is not a strict YYYY-MM-DD date.
    """
    raw = request.args.get(name, "").strip()
    if not raw:
        return None
    try:
        parsed = date.fromisoformat(raw)
    except ValueError:
        abort(400)
    # fromisoformat also accepts forms like 20260101; keep the format strict.
    if parsed.isoformat() != raw:
        abort(400)
    return raw


EXPENSE_CATEGORIES = (
    "Food",
    "Transport",
    "Bills",
    "Health",
    "Entertainment",
    "Shopping",
    "Other",
)
AMOUNT_PATTERN = re.compile(r"\d+(\.\d{1,2})?")
MAX_AMOUNT = Decimal("1000000")
MAX_DESCRIPTION_LENGTH = 200
DEFAULT_ROW_LIMIT = 5
MAX_CUSTOM_ROW_LIMIT = 1000


def read_category_arg():
    """Return a valid category from the query string, or None if blank."""
    raw = request.args.get("category", "").strip()
    if not raw:
        return None
    if raw not in EXPENSE_CATEGORIES:
        abort(400)
    return raw


def read_amount_filter(name):
    """Return a non-negative amount filter as a float, or None if blank.

    Aborts with 400 for anything that is not a plain amount.
    """
    raw = request.args.get(name, "").strip()
    if not raw:
        return None
    if not AMOUNT_PATTERN.fullmatch(raw):
        abort(400)
    amount = Decimal(raw)
    if amount > MAX_AMOUNT:
        abort(400)
    return float(amount)


def read_row_limit():
    """Return how many expense rows to list, or None for all.

    A typed custom number wins over the dropdown. Aborts with 400 for anything
    else.
    """
    custom = request.args.get("custom_limit", "").strip()
    if custom:
        if not custom.isdigit() or not 1 <= int(custom) <= MAX_CUSTOM_ROW_LIMIT:
            abort(400)
        return int(custom)

    choice = request.args.get("limit", "").strip() or str(DEFAULT_ROW_LIMIT)
    if choice == "all":
        return None
    if choice in ("5", "10", "20"):
        return int(choice)
    abort(400)


@app.route("/profile")
def profile():
    user_id = session.get("user_id")
    if user_id is None:
        return redirect(url_for("login"))

    user = get_user_by_id(user_id)
    if user is None:
        session.clear()
        return redirect(url_for("login"))

    start_date = read_date_arg("start_date")
    end_date = read_date_arg("end_date")
    if start_date and end_date and start_date > end_date:
        abort(400)

    category = read_category_arg()
    min_amount = read_amount_filter("min_amount")
    max_amount = read_amount_filter("max_amount")
    if min_amount is not None and max_amount is not None and min_amount > max_amount:
        abort(400)

    row_limit = read_row_limit()

    matching = get_expenses_by_user(
        user_id, start_date, end_date, category, min_amount, max_amount
    )
    expenses = matching if row_limit is None else matching[:row_limit]
    total = sum(expense["amount"] for expense in matching)
    breakdown = [
        {
            "category": row["category"],
            "total": row["total"],
            "count": row["count"],
            "percent": round(row["total"] / total * 100) if total else 0,
        }
        for row in get_category_totals(
            user_id, start_date, end_date, category, min_amount, max_amount
        )
    ]
    average = total / len(matching) if matching else 0
    return render_template(
        "profile.html",
        user=user,
        expenses=expenses,
        matching_count=len(matching),
        total=total,
        average=average,
        breakdown=breakdown,
        advice=build_advice(breakdown, total),
        start_date=start_date,
        end_date=end_date,
        categories=EXPENSE_CATEGORIES,
        category=category,
        min_amount=min_amount,
        max_amount=max_amount,
        min_amount_raw=request.args.get("min_amount", "").strip(),
        max_amount_raw=request.args.get("max_amount", "").strip(),
        row_limit=row_limit,
        custom_limit=request.args.get("custom_limit", "").strip(),
    )


def validate_expense_form(form):
    """Validate add-expense form data.

    Returns (cleaned, None) on success or (None, error_message) on the first
    failed rule. Checks run in spec order.
    """
    raw_amount = form.get("amount", "").strip()
    if not AMOUNT_PATTERN.fullmatch(raw_amount):
        return None, "Enter an amount greater than zero."
    amount = Decimal(raw_amount)
    if amount <= 0:
        return None, "Enter an amount greater than zero."
    if amount > MAX_AMOUNT:
        return None, "Amount must be 1,000,000 or less."

    category = form.get("category", "")
    if category not in EXPENSE_CATEGORIES:
        return None, "Choose a valid category."

    raw_date = form.get("date", "").strip()
    date_error = "Enter a valid date that is not in the future."
    try:
        parsed_date = date.fromisoformat(raw_date)
    except ValueError:
        return None, date_error
    # fromisoformat also accepts forms like 20260101; keep the format strict.
    if parsed_date.isoformat() != raw_date or parsed_date > date.today():
        return None, date_error

    description = form.get("description", "").strip()
    if len(description) > MAX_DESCRIPTION_LENGTH:
        return None, "Description must be 200 characters or fewer."

    cleaned = {
        "amount": float(amount.quantize(Decimal("0.01"))),
        "category": category,
        "date": raw_date,
        "description": description or None,
    }
    return cleaned, None


@app.route("/expenses/add", methods=["GET", "POST"])
def add_expense():
    user_id = session.get("user_id")
    if user_id is None:
        return redirect(url_for("login"))

    if request.method == "GET":
        return render_template(
            "add_expense.html",
            categories=EXPENSE_CATEGORIES,
            values={"date": date.today().isoformat()},
            error=None,
        )

    cleaned, error = validate_expense_form(request.form)
    if error:
        return render_template(
            "add_expense.html",
            categories=EXPENSE_CATEGORIES,
            values=request.form,
            error=error,
        ), 400

    insert_expense(
        user_id,
        cleaned["amount"],
        cleaned["category"],
        cleaned["date"],
        cleaned["description"],
    )
    return redirect(url_for("profile"))


@app.route("/expenses/<int:id>/edit", methods=["GET", "POST"])
def edit_expense(id):
    user_id = session.get("user_id")
    if user_id is None:
        return redirect(url_for("login"))

    expense = get_expense_by_id(id, user_id)
    if expense is None:
        abort(404)

    if request.method == "GET":
        return render_template(
            "edit_expense.html",
            categories=EXPENSE_CATEGORIES,
            expense=expense,
            values={
                "amount": f"{expense['amount']:.2f}",
                "category": expense["category"],
                "date": expense["date"],
                "description": expense["description"] or "",
            },
            error=None,
        )

    cleaned, error = validate_expense_form(request.form)
    if error:
        return render_template(
            "edit_expense.html",
            categories=EXPENSE_CATEGORIES,
            expense=expense,
            values=request.form,
            error=error,
        ), 400

    update_expense(
        id,
        user_id,
        cleaned["amount"],
        cleaned["category"],
        cleaned["date"],
        cleaned["description"],
    )
    return redirect(url_for("profile"))


@app.route("/expenses/<int:id>/delete", methods=["POST"])
def delete_expense(id):
    user_id = session.get("user_id")
    if user_id is None:
        return redirect(url_for("login"))

    if delete_expense_row(id, user_id) == 0:
        abort(404)

    return redirect(url_for("profile"))


if __name__ == "__main__":
    app.run(debug=True, port=5001)
