# Spec: Profile

## Overview
The profile page is the logged-in user's home screen: it greets them by name, shows their total spend, expense count and average, breaks spending down by category, offers spending tips, and lists every expense. It is where a user lands after signing in or registering, so it is the first real "app" page in the Spendly roadmap. The route `GET /profile`, the `profile.html` template, and `profile.css` already exist in the working tree and the route already calls `get_user_by_id()`, `get_expenses_by_user()` and `get_category_totals()`. This step turns that UI into a verified, spec-compliant page: auth-gated, empty-state aware, styled only through CSS variables, and extending `base.html`. It also marks `/profile` as implemented in CLAUDE.md.

## Depends on
- Step 01 — Database setup (`users` and `expenses` tables, `get_db()`, seed data)
- Step 02 — Registration (users exist with hashed passwords)
- Step 03 — Login and Logout (`session["user_id"]` is set on login and cleared on logout)

## Routes
- `GET /profile` — render the profile page for the signed-in user; redirect to `/login` if no session, and clear the session and redirect to `/login` if the user no longer exists — logged-in

No new routes. `/profile` is already registered in `app.py`; it is no longer a stub.

## Database changes
No database changes. The page uses existing helpers in `database/db.py`, all of which are already implemented and parameterised:
- `get_user_by_id(user_id)` — `SELECT id, name, email FROM users WHERE id = ?`
- `get_expenses_by_user(user_id)` — expenses newest first
- `get_category_totals(user_id)` — per-category `SUM` and `COUNT`, largest first

## Templates
- **Create:** none
- **Modify:**
  - `templates/profile.html` — only if verification finds a gap against the Definition of done (e.g. missing empty state, wrong currency formatting, unescaped output). Otherwise leave as is.
  - `static/css/profile.css` — only if a page class is unstyled or a hardcoded value is found. It currently contains no hex values.

## Files to change
- `CLAUDE.md` — in the "Implemented vs stub routes" table, change `GET /profile` from "Stub — Step 4" to "Implemented — renders `profile.html`"
- `templates/profile.html` — only if a gap is found (see above)
- `static/css/profile.css` — only if a gap is found (see above)

`app.py` and `database/db.py` are not expected to change. If verification shows the route needs a change, stop and report it rather than editing the route.

## Files to create
None.

## New dependencies
No new dependencies. Uses Flask `session`, `redirect`, `url_for`, `render_template`, and the existing DB helpers.

## Rules for implementation
- No SQLAlchemy or ORMs
- Parameterised queries only — never use f-strings in SQL
- Passwords hashed with werkzeug (no password handling is added in this step; do not touch auth code)
- Use CSS variables — never hardcode hex values
- All templates extend `base.html`
- Use `url_for()` for every internal link — never hardcode URLs
- Route function stays one responsibility: read session, fetch data via `database/db.py`, render template. Keep the advice and percentage calculations as they are unless a bug is found
- Do not implement any other stub route (`/logout` is already done in step 03; `/expenses/*` belong to steps 07–09)
- Monetary values are rendered with two decimals; never use `|safe` on user-supplied fields (name, email, category, description)

## Definition of done
- [ ] `GET /profile` with no session redirects to `/login`
- [ ] Logging in as `demo@spendly.com` / `demo123` redirects to `/profile` and the page renders with HTTP 200
- [ ] The header shows "Hi, Demo User", the email, and the total spent formatted with two decimals
- [ ] The three stat tiles show the expense count, the average per expense, and the number of categories, and they match the seeded data (8 expenses)
- [ ] "Where your money goes" shows one row per category with a bar whose width matches the percentage shown
- [ ] "Tips to spend less" shows at least one tip, and never more than three
- [ ] "Your expenses" lists all expenses newest first with date, category pill, description (or "—" if empty), and amount
- [ ] With a user who has no expenses, the page shows "No spending to show yet." and "No expenses yet." instead of an empty table, and the total is ₹0.00
- [ ] Setting a session `user_id` for a user id that does not exist clears the session and redirects to `/login`
- [ ] The navbar shows "Log out" while signed in and the page has no "coming in Step 4" stub text
- [ ] The page uses no hardcoded hex colours (`grep` for `#` in `static/css/profile.css` returns nothing)
- [ ] `templates/profile.html` extends `base.html` and every internal link uses `url_for()`
- [ ] A `<script>` or HTML in a stored description renders as escaped text (Jinja autoescape is on)
- [ ] CLAUDE.md lists `GET /profile` as implemented
