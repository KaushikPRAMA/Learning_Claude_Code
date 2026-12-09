# Spec: Delete Expense

## Overview
Users can add and edit expenses, but a duplicate or mistaken entry can't be removed. `/expenses/<id>/delete` is still a placeholder string. This step turns it into a real action: a signed-in user removes one of their own expenses from the profile page, and on success is sent back to `/profile` where the row, totals, category breakdown and tips no longer include it. Only the owner of an expense can delete it: any other user, or a non-existent id, gets a 404 and nothing is removed. It exists at this stage of the roadmap because Steps 7 and 8 already give the user a full add/edit loop, and delete is the last expense-management action needed to complete CRUD on expenses.

Deletion is a state-changing action, so the route accepts `POST` only. A plain `GET` link would let any page, image or prefetcher delete an expense. The roadmap table in `CLAUDE.md` lists this route as `GET`; this spec overrides that to `POST` and the table is updated as part of this step (see Files to change).

## Depends on
- Step 01 — Database setup (`expenses` table, `get_db()` with `PRAGMA foreign_keys = ON`)
- Step 03 — Login and Logout (`session["user_id"]` gates the route)
- Step 04 — Profile (the page a successful delete redirects to, and where the Delete button lives)
- Step 05 — Date filter (a deleted expense must disappear from a filtered view)
- Step 07 — Add Expense (the expense rows and totals this step removes from)
- Step 08 — Edit Expense (`get_expense_by_id()` and the Actions column in `profile.html` that this step extends)

## Routes
- `POST /expenses/<int:id>/delete` — delete the expense if it belongs to the signed-in user, then redirect to `/profile` — logged-in, owner only
- `GET /expenses/<int:id>/delete` — not allowed; returns HTTP 405 (Flask default for a route registered with `methods=["POST"]`)

Behaviour:
- No session → redirect to `/login` (POST). Nothing is read or written.
- Expense id does not exist, or belongs to a different user → `abort(404)`. Do not reveal whether the id exists for someone else. Nothing is deleted.
- Valid owner → delete the row, redirect (HTTP 302) to `url_for('profile')`.
- The old placeholder string "Delete expense — coming in Step 9" is removed.

Route function stays thin: read session, call the DB delete helper, `abort(404)` if zero rows were removed, redirect. No SQL in the route.

## Database changes
No schema changes. One new helper in `database/db.py`:

- `delete_expense(expense_id, user_id)` — deletes one row scoped to `user_id` and returns the number of rows deleted (`cursor.rowcount`). Returns `0` if the id is missing or belongs to another user, so the route can return 404.

SQL must use `?` placeholders:
```sql
DELETE FROM expenses
WHERE id = ? AND user_id = ?
```

Ownership is enforced in the database, not only in the route. The `user_id` always comes from `session["user_id"]`, never from the form or the URL. `get_db()` already enables foreign keys; `expenses` has no child tables, so no cascade is needed.

## Templates
- **Create:** none.
- **Modify:**
  - `templates/profile.html` — in the existing "Actions" column (added in Step 8), next to the "Edit" link, add a small `<form method="post" action="{{ url_for('delete_expense', id=expense.id) }}">` containing a submit button labelled "Delete". Use the existing `btn-ghost` class or a sibling class already defined in `profile.css`/`style.css`; do not add new styles unless unavoidable, and then only with CSS variables. No JavaScript confirm dialog (no-JS constraint); the button is a direct POST.

## Files to change
- `app.py` — replace the `delete_expense` placeholder with a `POST`-only route (`methods=["POST"]`); import `delete_expense` from `database.db`. Do not change `/profile`, `/expenses/add`, `/expenses/<id>/edit`, or the date filter.
- `database/db.py` — add `delete_expense()`.
- `templates/profile.html` — add the per-row Delete form (see Templates).
- `CLAUDE.md` — in the "Implemented vs stub routes" table, change `GET /expenses/<id>/delete` to `POST /expenses/<id>/delete` and mark it "Implemented — Step 9".

## Files to create
- `tests/test_delete_expense.py` — pytest coverage for the rules in this spec (auth redirect, 404 for missing and foreign ids, successful delete, GET returns 405, row removed from profile totals).

## New dependencies
No new dependencies. Uses Flask `abort`, `redirect`, `session`, `url_for`, which are already imported.

## Rules for implementation
- No SQLAlchemy or ORMs
- Parameterised queries only — `?` placeholders in `delete_expense()`; never build SQL with f-strings or concatenation
- Passwords hashed with werkzeug (no password handling is touched in this step)
- Use CSS variables — never hardcode hex values
- All templates extend `base.html`
- Use `url_for()` for every internal link and the form action
- Use `abort(404)` when the expense is missing or not owned by the signed-in user; never return a raw string
- Route is `POST` only; do not register `GET`
- The user id always comes from `session["user_id"]`, never from a form field or the URL
- Ownership is checked in SQL (`WHERE id = ? AND user_id = ?`), not only by comparing in Python
- Do not add any JavaScript. The delete form works with a plain POST submit.
- Do not change `/profile` logic, the date filter, `/logout`, the add-expense route, or the edit-expense route

## Definition of done
- [ ] `POST /expenses/<id>/delete` with no session redirects to `/login` and deletes nothing
- [ ] `GET /expenses/<id>/delete` returns HTTP 405 and deletes nothing
- [ ] Signed in as `demo@spendly.com` / `demo123`, `POST /expenses/<id>/delete` for one of that user's expenses returns HTTP 302 to `/profile`
- [ ] After the delete, that expense no longer appears in "Your expenses" on `/profile`
- [ ] After the delete, the header total, expense count and category breakdown on `/profile` reflect the removal
- [ ] `POST /expenses/<id>/delete` for an id that does not exist returns HTTP 404
- [ ] Signed in as one user, `POST /expenses/<id>/delete` for an expense owned by a different user returns HTTP 404 and the other user's expense still exists
- [ ] Submitting a form with a `user_id` field cannot delete another user's expense
- [ ] Each row on `/profile` shows a "Delete" button next to "Edit", and the button's form action points at that row's expense id
- [ ] An expense dated inside an active `/profile` date filter disappears from the filtered view after delete
- [ ] `GET /expenses/<id>/delete` no longer returns the placeholder text "coming in Step 9"
- [ ] `grep` for `#` in any new or changed CSS returns nothing
- [ ] `CLAUDE.md` stub table shows `POST /expenses/<id>/delete` as implemented
- [ ] `pytest` passes, including the new `tests/test_delete_expense.py`
