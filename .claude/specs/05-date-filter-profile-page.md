# Spec: Date Filter for Profile Page

## Overview
The profile page currently shows every expense the user has ever recorded, so the totals, stat tiles, category breakdown and tips describe all time. This step adds an optional date range filter to `/profile`. The user picks a start date and/or an end date, and the whole page (header total, stat tiles, "Where your money goes", tips and "Your expenses") is recalculated for only the expenses that fall inside that range. The filter is a plain GET form, so the filtered view is bookmarkable and needs no JavaScript, which keeps with the vanilla-JS-only constraint. It exists at this stage of the roadmap because the profile page is now the user's main overview screen, and once expenses can be added (Step 7) users will need to answer "what did I spend this month?" without scrolling through every record.

## Depends on
- Step 01 — Database setup (`expenses.date` stored as ISO `YYYY-MM-DD` text, `get_db()`)
- Step 03 — Login and Logout (`session["user_id"]` gates the page)
- Step 04 — Profile (the `/profile` route, `profile.html`, and the `get_expenses_by_user()` / `get_category_totals()` helpers exist)

## Routes
No new routes. `GET /profile` gains two optional query parameters:
- `start_date` — inclusive lower bound, `YYYY-MM-DD`, optional
- `end_date` — inclusive upper bound, `YYYY-MM-DD`, optional

Behaviour:
- Neither parameter given → unfiltered page, identical to today.
- Either value is not a valid `YYYY-MM-DD` date → `abort(400)`.
- `start_date` later than `end_date` → `abort(400)`.
- Empty string for either parameter (the form submits blanks when a field is left empty) → treated as not given.

`GET /profile` — render the profile page for the signed-in user, filtered by the optional date range — logged-in

## Database changes
No schema changes. Both helpers gain optional date bounds. Use the same parameterised pattern for both, with `NULL` meaning "no bound":

```sql
WHERE user_id = ?
  AND (? IS NULL OR date >= ?)
  AND (? IS NULL OR date <= ?)
```

- `get_expenses_by_user(user_id, start_date=None, end_date=None)` — same ordering as today (`date DESC, id DESC`).
- `get_category_totals(user_id, start_date=None, end_date=None)` — same grouping and ordering as today.

Dates are compared as ISO text, which sorts correctly for `YYYY-MM-DD`. Never interpolate the dates into the SQL string.

## Templates
- **Create:** none
- **Modify:**
  - `templates/profile.html`
    - Add a filter form above the stat tiles: two `<input type="date">` fields named `start_date` and `end_date`, pre-filled with the current values, a submit button labelled "Apply", and a "Clear" link back to `url_for('profile')`. The form uses `method="get"` and `action="{{ url_for('profile') }}"`.
    - Show the active range in the page (for example "Showing 2026-01-01 to 2026-01-31") only when a filter is applied.
    - When a filter is applied and it matches no expenses, show "No expenses in this date range." in place of "No expenses yet." (and the breakdown's "No spending to show yet." stays as it is).
  - `static/css/profile.css` — add styles for the filter form using existing CSS variables only.

## Files to change
- `app.py` — `profile()` reads and validates `start_date` / `end_date` from `request.args`, passes them to the helpers, and passes the raw values back to the template. Validation uses `abort(400)`. Date parsing uses `datetime.date.fromisoformat()`. Keep the route to one job: parse input, fetch, render.
- `database/db.py` — `get_expenses_by_user()` and `get_category_totals()` accept optional `start_date` and `end_date`.
- `templates/profile.html` — filter form, active-range note, filtered empty state.
- `static/css/profile.css` — filter form styles.

## Files to create
None.

## New dependencies
No new dependencies. Uses the standard library `datetime` module, Flask `request` and `abort`, and the existing DB helpers.

## Rules for implementation
- No SQLAlchemy or ORMs
- Parameterised queries only. The date filter SQL must use `?` placeholders; never build SQL with f-strings or string concatenation of user input.
- Passwords hashed with werkzeug (no password handling is touched in this step)
- Use CSS variables — never hardcode hex values
- All templates extend `base.html`
- Use `url_for()` for every internal link, including the form action and the "Clear" link
- Use `abort(400)` for invalid input, not a bare string return
- Do not touch `/logout` or any `/expenses/*` stub routes
- Dates are inclusive on both ends: an expense dated exactly on `start_date` or `end_date` is included
- Keep the existing advice and percentage calculations unchanged. They simply run on the filtered data.
- Do not add any JavaScript. The filter works with a plain GET form submit.
- Remember that `get_db()` must run `PRAGMA foreign_keys = ON` (already done; do not bypass it)

## Definition of done
- [ ] `GET /profile` with no session still redirects to `/login`
- [ ] `GET /profile` with no query parameters renders the same totals, stats, breakdown and expense list as before this change (8 seeded expenses for `demo@spendly.com`)
- [ ] `GET /profile?start_date=<d1>&end_date=<d2>` lists only expenses with `d1 <= date <= d2`, and the header total, the three stat tiles, the breakdown and the tips all reflect only those expenses
- [ ] An expense dated exactly on `start_date` and one dated exactly on `end_date` are both included
- [ ] Setting only `start_date` returns expenses on or after that date; setting only `end_date` returns expenses on or before it
- [ ] A range with no matching expenses shows "No expenses in this date range." and a total of ₹0.00, and the page returns HTTP 200
- [ ] `GET /profile?start_date=not-a-date` returns HTTP 400
- [ ] `GET /profile?start_date=2026-02-01&end_date=2026-01-01` returns HTTP 400
- [ ] `GET /profile?start_date=` (empty value) behaves as an unfiltered page, not as an error
- [ ] The filter form's two date inputs are pre-filled with the values currently applied
- [ ] The "Clear" link returns to `/profile` with no filter applied
- [ ] The active range note appears only when a filter is applied
- [ ] Submitting a date value containing SQL (e.g. `2026-01-01' OR '1'='1`) returns HTTP 400 and does not alter results
- [ ] `grep` for `#` in `static/css/profile.css` returns nothing
- [ ] `templates/profile.html` extends `base.html` and every internal link and the form action use `url_for()`
- [ ] `pytest` passes, including any new tests covering the filter behaviour above
