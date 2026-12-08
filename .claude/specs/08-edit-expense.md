# Spec: Edit Expense

## Overview
Users can add and list expenses, but a mistake (wrong amount, wrong category, typo in the description) can't be fixed. `/expenses/<id>/edit` is still a placeholder string. This step turns it into a real form that is pre-filled with an existing expense. A signed-in user changes any of the four fields, using the same rules as the add form, and on success is sent back to `/profile` where the updated row, totals, category breakdown and tips all reflect the change. Only the owner of an expense can edit it: any other user, or a non-existent id, gets a 404. It exists at this stage of the roadmap because the add form (Step 7) is in place and the profile page already shows the data being corrected, while delete (Step 9) is the only remaining expense-management action after this.

## Depends on
- Step 01 — Database setup (`expenses` table, `get_db()` with `PRAGMA foreign_keys = ON`)
- Step 03 — Login and Logout (`session["user_id"]` gates the route)
- Step 04 — Profile (the page a successful save redirects to, and where edits are visible)
- Step 05 — Date filter (an edited expense must move in or out of a filtered range correctly)
- Step 07 — Add Expense (`EXPENSE_CATEGORIES`, `validate_expense_form()`, and the `add_expense.html` form pattern are reused)

## Routes
- `GET /expenses/<int:id>/edit` — render the edit form pre-filled with the expense — logged-in, owner only
- `POST /expenses/<int:id>/edit` — validate the submitted form, update the expense, redirect to `/profile` on success — logged-in, owner only

Behaviour:
- No session → redirect to `/login` (both methods). Nothing is read or written.
- Expense id does not exist, or belongs to a different user → `abort(404)` (both methods). Do not reveal whether the id exists for someone else.
- `GET` renders the form with `amount`, `category`, `date` and `description` filled from the stored row. A `NULL` description shows as an empty field.
- `POST` with any invalid field → re-render the edit form with HTTP 400, keep the values the user submitted, show the inline error message, and do not change the row.
- `POST` with valid data → update the row, redirect (HTTP 302) to `url_for('profile')`.
- The old placeholder string for `GET /expenses/<id>/edit` is removed.

Validation: reuse `validate_expense_form()` from Step 7 unchanged. Same rules, same order, same error messages:
1. `amount` — "Enter an amount greater than zero."
2. `category` — "Choose a valid category."
3. `date` — strict `YYYY-MM-DD`, not in the future — "Enter a valid date that is not in the future."
4. `description` — optional, trimmed, empty → `NULL`, max 200 — "Description must be 200 characters or fewer."

Route function stays thin: read session, check ownership via the DB helper, read form, call the validation helper, call the DB helper, render or redirect. No validation logic inline in the route.

## Database changes
No schema changes. Two new helpers in `database/db.py`:

- `get_expense_by_id(expense_id, user_id)` — returns the expense row (`id, amount, category, date, description`) only if it belongs to `user_id`, otherwise `None`.
- `update_expense(expense_id, user_id, amount, category, date, description)` — updates one row, scoped to `user_id`, and returns nothing. Returns the number of rows changed so the route can detect a missing or foreign row if needed.

SQL must use `?` placeholders:
```sql
SELECT id, amount, category, date, description
FROM expenses
WHERE id = ? AND user_id = ?

UPDATE expenses
SET amount = ?, category = ?, date = ?, description = ?
WHERE id = ? AND user_id = ?
```

Both queries filter on `user_id`, so ownership is enforced in the database, not only in the route. `get_db()` already enables foreign keys. The `user_id` always comes from `session["user_id"]`, never from the form or the URL.

## Templates
- **Create:**
  - `templates/edit_expense.html` — extends `base.html`. Sets the page title block to "Edit expense — Spendly" and loads `css/add-expense.css` in the `head` block (reuses the Step 7 form styles, no new stylesheet). Contains:
    - A `method="post"` form with `action="{{ url_for('edit_expense', id=expense.id) }}"`
    - `amount` — `<input type="number" step="0.01" min="0.01" name="amount">`
    - `category` — `<select name="category">` with one `<option>` per allowed category, plus an empty placeholder option; the stored category is selected
    - `date` — `<input type="date" name="date">`
    - `description` — `<input type="text" name="description" maxlength="200">`
    - A submit button labelled "Save changes" and a "Cancel" link to `url_for('profile')`
    - An error message block shown only when an error exists
    - Values re-filled from the submitted data on a 400 response, otherwise from the stored row
- **Modify:**
  - `templates/profile.html` — add an "Actions" column to the expense table with an "Edit" link per row to `url_for('edit_expense', id=expense.id)`. No change to the `/profile` route.

## Files to change
- `app.py` — replace the `edit_expense` placeholder with a `GET`/`POST` route (`methods=["GET", "POST"]`); import `get_expense_by_id` and `update_expense` from `database.db`. Reuse `EXPENSE_CATEGORIES` and `validate_expense_form()` as they are.
- `database/db.py` — add `get_expense_by_id()` and `update_expense()`.
- `templates/profile.html` — add the per-row Edit link (see Templates).

## Files to create
- `templates/edit_expense.html`

## New dependencies
No new dependencies. Uses Flask `abort`, `request`, `session`, `redirect`, `url_for`, `render_template`, which are already imported.

## Rules for implementation
- No SQLAlchemy or ORMs
- Parameterised queries only — `?` placeholders in both new helpers; never build SQL with f-strings or concatenation
- Passwords hashed with werkzeug (no password handling is touched in this step)
- Use CSS variables — never hardcode hex values; do not add new styles beyond what `add-expense.css` already provides unless needed for the edit form, and then only with CSS variables
- All templates extend `base.html`
- Use `url_for()` for every internal link, including the form action and the "Cancel" link
- Use `abort(404)` when the expense is missing or not owned by the signed-in user; use `abort(400)` only for malformed input; for invalid form input, re-render the template with status 400 (this matches the add-expense and `/register` pattern)
- Do not implement `/expenses/<id>/delete` (Step 9)
- Do not change `/profile` logic, the date filter, `/logout`, or the add-expense route
- The user id always comes from `session["user_id"]`, never from a form field or the URL
- Ownership is checked in SQL (`WHERE id = ? AND user_id = ?`), not only by comparing in Python
- Store `amount` as a number, not a string; round to 2 decimals before updating
- Escape all echoed values; never use `|safe` on the description or any user input
- Do not add any JavaScript. The form works with a plain POST submit.

## Definition of done
- [ ] `GET /expenses/<id>/edit` with no session redirects to `/login`
- [ ] `POST /expenses/<id>/edit` with no session redirects to `/login` and changes nothing
- [ ] Signed in as `demo@spendly.com` / `demo123`, `GET /expenses/<id>/edit` for one of that user's expenses returns HTTP 200 and renders the form extending the base layout
- [ ] The form is pre-filled with that expense's stored amount, category, date and description
- [ ] The category dropdown lists exactly: Food, Transport, Bills, Health, Entertainment, Shopping, Other, with the stored category selected
- [ ] `GET /expenses/<id>/edit` for an id that does not exist returns HTTP 404
- [ ] Signed in as one user, `GET` and `POST /expenses/<id>/edit` for an expense owned by a different user return HTTP 404 and change nothing
- [ ] Submitting valid changes (for example amount `42.50`, category `Transport`, description `Edited note`) returns a 302 to `/profile`, and the new values show in "Your expenses"
- [ ] After a valid edit, the header total, expense count and category breakdown on `/profile` reflect the change
- [ ] Clearing the description and saving stores `NULL`, and the profile shows "—" for it
- [ ] An amount of `0`, a negative amount, a non-number, and an amount with 3 decimals each return HTTP 400 with the amount error and leave the row unchanged
- [ ] A category not in the allowed list (e.g. `Hacked`) returns HTTP 400 and leaves the row unchanged
- [ ] A date such as `2026-13-01`, `not-a-date`, or tomorrow's date returns HTTP 400 and leaves the row unchanged
- [ ] A description of 201 characters returns HTTP 400 and leaves the row unchanged
- [ ] After a 400 response, the values the user submitted are still shown in the form, and the form action still points at the same expense id
- [ ] A description containing `<script>alert(1)</script>` appears on `/profile` as escaped text and does not execute
- [ ] Submitting a form with a `user_id` field does not move the expense to another user
- [ ] `GET /expenses/<id>/edit` no longer returns the placeholder text "coming in Step 8"
- [ ] `grep` for `#` in any new CSS returns nothing; any CSS added uses existing variables only
- [ ] `templates/edit_expense.html` extends `base.html`, and every internal link and the form action use `url_for()`
- [ ] An edited expense dated inside an active `/profile` date filter is included, and one moved outside the range disappears from the filtered view
- [ ] `pytest` passes, including new tests covering the rules above
