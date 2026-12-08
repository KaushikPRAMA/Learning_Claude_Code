# Spec: Add Expense

## Overview
Users can record spending, but there is no way to enter an expense yet: `/expenses/add` is still a placeholder string. This step turns that route into a real form. A signed-in user enters an amount, picks a category from a fixed list, chooses a date (defaulting to today) and optionally adds a description. On success the expense is saved for that user and they are sent back to `/profile`, where the new expense appears in the list, totals, category breakdown and tips. It exists at this stage of the roadmap because the profile page (Step 4) and date filter (Step 5) are only useful once there is a way to get real data in, and the edit and delete steps (8 and 9) depend on expenses being creatable first.

## Depends on
- Step 01 — Database setup (`expenses` table, `get_db()` with `PRAGMA foreign_keys = ON`)
- Step 03 — Login and Logout (`session["user_id"]` gates the route)
- Step 04 — Profile (the page a successful submit redirects to)
- Step 05 — Date filter (new expenses must show up correctly under the date filter)

## Routes
- `GET /expenses/add` — render the add-expense form — logged-in
- `POST /expenses/add` — validate the submitted form, insert the expense for the signed-in user, redirect to `/profile` on success — logged-in

Behaviour:
- No session → redirect to `/login` (both methods).
- `GET` renders the form with the date pre-filled to today's date (ISO `YYYY-MM-DD`) and the category select showing the fixed list.
- `POST` with any invalid field → re-render the form with HTTP 400, keep the values the user entered, and show an inline error message.
- `POST` with valid data → insert the row, redirect (HTTP 302) to `url_for('profile')`.
- The old placeholder string for `GET /expenses/add` is removed.

Validation rules (checked in this order, first failure wins):
1. `amount` — required; must parse as a number with at most 2 decimal places; must be greater than 0 and no more than 1,000,000. Error: "Enter an amount greater than zero."
2. `category` — required; must be one of: `Food`, `Transport`, `Bills`, `Health`, `Entertainment`, `Shopping`, `Other`. Error: "Choose a valid category."
3. `date` — required; must be a strict `YYYY-MM-DD` date (same strictness as `read_date_arg`); must not be in the future. Error: "Enter a valid date that is not in the future."
4. `description` — optional; trimmed; empty string is stored as `NULL`; maximum 200 characters. Error: "Description must be 200 characters or fewer."

Route function stays thin: read session, read form, call a validation helper, call the DB helper, render or redirect. Validation logic lives in a small helper in `app.py` (for example `validate_expense_form(form)`) that returns the cleaned values or an error message.

## Database changes
No schema changes. One new helper in `database/db.py`:

- `add_expense(user_id, amount, category, date, description)` — inserts one row into `expenses` and returns the new id.

SQL must use `?` placeholders:
```sql
INSERT INTO expenses (user_id, amount, category, date, description)
VALUES (?, ?, ?, ?, ?)
```

The `expenses` table already has `user_id INTEGER NOT NULL REFERENCES users(id)`, so the foreign key is enforced because `get_db()` turns on `PRAGMA foreign_keys`. The route must pass `user_id` from `session`, never from the form.

## Templates
- **Create:**
  - `templates/add_expense.html` — extends `base.html`. Sets the page title block to "Add expense — Spendly" and loads `css/add-expense.css` in the `head` block. Contains:
    - A `method="post"` form with `action="{{ url_for('add_expense') }}"`
    - `amount` — `<input type="number" step="0.01" min="0.01" name="amount">`
    - `category` — `<select name="category">` with one `<option>` per allowed category, plus an empty placeholder option
    - `date` — `<input type="date" name="date">`
    - `description` — `<input type="text" name="description" maxlength="200">`
    - A submit button labelled "Save expense" and a "Cancel" link to `url_for('profile')`
    - An error message block shown only when an error exists
    - Form values re-filled from the submitted data on a 400 response
- **Modify:**
  - `templates/base.html` — only if it has no `head` block (it does at line 12, so likely no change is needed).

## Files to change
- `app.py` — replace the `add_expense` placeholder with a `GET`/`POST` route; add the validation helper and the allowed-category constant; import `add_expense` from `database.db`. Add `date.today()` for the default and the future-date check (the `date` import already exists).
- `database/db.py` — add `add_expense()`.

## Files to create
- `templates/add_expense.html`
- `static/css/add-expense.css` — styles for the form using existing CSS variables only.

## New dependencies
No new dependencies. Uses the standard library `datetime` and Flask `request`, `session`, `redirect`, `url_for`, `render_template`, `flash` (already imported in `app.py`).

## Rules for implementation
- No SQLAlchemy or ORMs
- Parameterised queries only — the INSERT uses `?` placeholders; never build SQL with f-strings or concatenation
- Passwords hashed with werkzeug (no password handling is touched in this step)
- Use CSS variables — never hardcode hex values in `add-expense.css`
- All templates extend `base.html`
- Use `url_for()` for every internal link, including the form action and the "Cancel" link
- Use `abort(400)` only for malformed query input; for invalid form input, re-render the template with status 400 (this matches the existing `/register` and `/login` pattern)
- Do not implement `/expenses/<id>/edit` or `/expenses/<id>/delete` (Steps 8 and 9)
- Do not touch `/logout`, `/profile` logic, or the date filter code
- The user id always comes from `session["user_id"]`, never from a form field
- Store `amount` as a number, not a string; round to 2 decimals before inserting
- Escape all echoed values; never use `|safe` on the description or any user input
- Do not add any JavaScript. The form works with a plain POST submit.

## Definition of done
- [ ] `GET /expenses/add` with no session redirects to `/login`
- [ ] `POST /expenses/add` with no session redirects to `/login` and inserts nothing
- [ ] Signed in as `demo@spendly.com` / `demo123`, `GET /expenses/add` returns HTTP 200 and renders the form extending the base layout
- [ ] The date input is pre-filled with today's date
- [ ] The category dropdown lists exactly: Food, Transport, Bills, Health, Entertainment, Shopping, Other
- [ ] Submitting a valid expense (amount `42.50`, category `Food`, today's date, description `Test lunch`) returns a 302 to `/profile`, and the expense appears in "Your expenses" with the correct amount
- [ ] After that submit, the header total, expense count and category breakdown on `/profile` all increase by the new expense
- [ ] Submitting with an empty description saves the expense with a `NULL` description, and the profile shows "—" for it
- [ ] An amount of `0`, a negative amount, a non-number, and an amount with 3 decimals each return HTTP 400 with the amount error and insert nothing
- [ ] A category not in the allowed list (e.g. `Hacked`) returns HTTP 400 and inserts nothing
- [ ] A date such as `2026-13-01`, `not-a-date`, or tomorrow's date returns HTTP 400 and inserts nothing
- [ ] A description of 201 characters returns HTTP 400 and inserts nothing
- [ ] After a 400 response, the previously entered amount, category, date and description are still shown in the form
- [ ] A description containing `<script>alert(1)</script>` appears on `/profile` as escaped text and does not execute
- [ ] Submitting a form with a `user_id` field does not change which user the expense is saved for
- [ ] `GET /expenses/add` no longer returns the placeholder text "coming in Step 7"
- [ ] `grep` for `#` in `static/css/add-expense.css` returns nothing
- [ ] `templates/add_expense.html` extends `base.html` and every internal link and the form action use `url_for()`
- [ ] `/profile` date filter still works with the new expense (an expense dated on `start_date` or `end_date` is included)
- [ ] `pytest` passes, including new tests covering the rules above
