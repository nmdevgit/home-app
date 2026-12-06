# Home App - PM Status / Resume Point

If a session ends or tokens run out: read this file, then continue from "Next up".
PM (main Claude session) approves agent requests while the user (Nick) is away.

## Decisions (locked)
- Streamlit app, deployed free on Streamlit Community Cloud from GitHub. Python 3.12, venv at `.venv`.
- Data: Supabase (free Postgres + Supabase Auth). Two users with separate logins: Nick, Natalie.
- No data deletion: soft-delete only (`archived_at`); DB blocks DELETE (RLS has no delete policy + trigger). Stay within free tier (500 MB).
- Dev/tests use a SQLite repo implementing the same `Repository` protocol (`core/repo.py`).
- Computer off must not affect the service (everything runs in the cloud).
- Features v1: tasks/chores (assignee, due date, recurrence), grocery list, today dashboard.
- Allowed deps (PM-approved): streamlit, supabase, pytest, ruff. Anything else: ask PM.
- NOT allowed without Nick: creating accounts, pushing to GitHub, touching real Supabase, commits.

## Roles / ownership
- Researcher (opus): read-only; writes `docs/research.md` only.
- Backend (sonnet): `core/` (except repo.py), `supabase/`, `tests/`, `requirements.txt`.
- Frontend (sonnet): `app.py`, `views/`, `.streamlit/config.toml`, `.streamlit/secrets.toml.example`.
- Contract `core/repo.py` is PM-owned; request changes via PM.

## Progress
- [x] venv (.venv, Python 3.12.9), contract, plan
- [ ] Research (auth approach, RLS, keep-alive vs 7-day pause, Streamlit Cloud gotchas)
- [ ] Backend: SQLite repo + tests, Supabase repo, migration SQL, auth module
- [ ] Frontend: login, tasks, grocery, dashboard
- [ ] PM review, ruff/pytest green
- [ ] Deploy guide for Nick (GitHub + Supabase + Streamlit Cloud steps)

## DEPLOYED 2026-11-23
Supabase project + both users + household_members/profiles rows done; sign-ups off. GitHub repo nmdevgit/home-app (public, pushed). Streamlit Cloud app deployed; Nick and Natalie logins both confirmed working; Tasks page defaults to All (pushed). Pending: phone home-screen shortcuts, backup repo (backup/README.md) - SKIPPED by Nick, don't push it unless asked (local folder C:\Users\nickm\home-app-backups is unused and can be deleted). Consequence: open the app weekly or Supabase free pauses after 7 days; no backups exist.
Lessons: SUPABASE_URL must start with https://; placeholder secret values give a generic "sign-in failed". TODO: show a clear config error for a bad URL/key instead of a raw exception.

## ROUND 1+2 (started 2026-11-23, approved by Nick)
Scope: search+priority on tasks; grocery categories/frequent items/edit; Archive (restore) screen + "Done this week" history; storage meter (Settings page); meal planner -> grocery; bills tracker (monthly total); shared notes; chore rotation. Contract extended in core/repo.py (PM-owned). Backend: core/ + supabase/migrations/0002_round2.sql (+tests). Frontend: views/, ui/, app.py. Text only, every list has a limit, nothing cached across users. 0002 SQL must be pasted into Supabase by Nick before the new pages work. No push until Nick says so. Round 3 (stats, calendar view, email reminders) NOT approved yet.
If a session dies: check which files exist/tests pass, respawn missing role from this description.

## ROUND 3 (started 2026-11-23, approved "go" by Nick): UI redesign + more features
Round 1+2 pushed & live; 0002 run in Supabase; 0003 (column grants fix) written, Nick running it. Round 3 scope: modern UI (theme/cards/badges/person colours, redesigned Today/Tasks/Grocery, mobile-first) + agenda view, stats (chores per person), quick-add parser (local, no AI), CSV export in Settings, shared expenses (who owes whom), templates (shopping lists + recipes), subtasks, Task.completed_by. Contract extended in core/repo.py. Backend: core/ + supabase/migrations/0004_round3.sql (LESSON: Supabase default-grants table-wide UPDATE; new tables MUST `revoke update ... from authenticated` before column-level grants) + core/quickadd.py, core/stats.py, rules.expense_balance_cents. Frontend: ui/theme.py, views/, app.py, .streamlit/config.toml. No push until Nick says. Email reminders NOT approved.

## Next up
v1 code COMPLETE and PM-reviewed (60 pytest pass, ruff clean, SQL reviewed, no secrets in repo). docs/DEPLOY.md written.
Waiting on Nick (back tomorrow): decide public/private repo, give APP_TZ, then do the account steps in docs/DEPLOY.md; first real-Supabase test is still outstanding.
DECIDED by Nick 2026-11-23: APP_TZ=Australia/Sydney; app repo PUBLIC (final; supersedes private); backups in a separate PRIVATE repo; login emails are given to Streamlit secrets (NICK_EMAIL/NATALIE_EMAIL) only; NEVER write them in repo files (repo is public).
PARKED by Nick (do not build unless he asks again): Gmail read/summarize/draft-reply feature (needs Claude API key = small cost, Google OAuth; draft-only recommended).
Optional next work (not started): GitHub Action for daily backup + keep-alive (see docs/research.md), git init + first commit, restore-archived UI, dashboard polish.

## Log
- 2026-11-23 PM: researcher DONE (docs/research.md). tzdata approved+installed. Sent decisions to backend (RLS/household_members, idempotent complete, APP_TZ clock, auth per-session) and frontend (session_state client, secrets names SUPABASE_URL/SUPABASE_KEY/APP_TZ). Open for Nick: public vs private GitHub repo (research recommends public app repo + separate private repo for daily backup/keep-alive job); Streamlit app sleeps after 12h idle (accepted for v1).
- 2026-11-23 PM: venv (3.12.9) created; deps installed (streamlit, supabase, pytest, ruff); contract core/repo.py written; 3 agents spawned.
- 2026-11-23 backend: core/{errors,rules,clock,sqlite_repo,supabase_repo,auth}.py, supabase/migrations/0001_init.sql (household_members+is_member RLS, no delete/truncate), tests (49 pass), pyproject ruff cfg. Pending: pin streamlit/supabase in requirements.txt (not installed in venv).
- 2026-11-23 frontend: app.py, views/{login,dashboard,tasks,grocery}.py, ui/, .streamlit config+secrets example done; dev mode (HOME_APP_DEV=1) boots, 8 UI tests pass, ruff clean. Cloud path untested (no Supabase).
- 2026-11-23 frontend: today via core.clock+APP_TZ (st.error on invalid); email->person only via NICK_EMAIL/NATALIE_EMAIL, unmatched account is signed out with message.
- 2026-11-23 backend: pinned deps; verified auth vs supabase 2.34.1; recurrence rolls forward to first occurrence >= today (APP_TZ). Archived-row restore is manual in the Supabase dashboard (set archived_at = null); no app/repo restore in v1.
- 2026-11-23 frontend round 2: views/{archive,meals,bills,notes,settings}.py new; tasks (search/priority/rotate), grocery (categories/frequent/edit), dashboard (bills+meals) updated; ui/money.py, grouping helpers; app.py nav grouped (Today/Tasks/Grocery, Plan, More). Tests: tests/test_ui_pages.py (fake repo), test_ui_pages_sqlite.py; 85 pass, ruff clean, dev boot on :8599 returns 200. Cloud path untested; needs 0002 SQL applied.
- 2026-11-23 backend: round 2 DONE in both repos (SqliteRepository + SupabaseRepository): task priority/rotate/limit/done/archived+restore, grocery category/update/archived/restore/frequent, meals (+meal_to_grocery), bills (+mark_bill_paid advance), notes, storage_usage; rules.monthly_equivalent_cents/next_bill_due/clamp_limit; supabase/migrations/0002_round2.sql written (NOT run; Nick pastes it after 0001); tests added, 127 pytest pass, ruff clean.
- 2026-11-23 backend round 3 DONE (both repos): Task.completed_by, subtasks, expenses, templates, list_members, export_rows (paged 1000/req on Supabase); rules.expense_balance_cents, core/stats.py, core/quickadd.py; supabase/migrations/0004_round3.sql written (NOT run; Nick pastes after 0001-0003, and BEFORE deploying code, since task selects now include completed_by). Tests tests/test_round3_{sqlite,supabase,logic}.py; ruff clean.
- 2026-11-23 frontend round 3: ui/{theme,taskui,export}.py (scoped CSS, cards, badges, avatars, hero), config.toml light/dark theme; Today/Tasks/Grocery redesigned (quick-add preview, schedule groups, subtasks, aisles, saved lists); new views agenda/stats/expenses/templates; Settings 'Download my data' zip; nav Today/Tasks/Grocery | Plan | Lists | More; tests/test_ui_round3.py (36 tests). Dev boot :8599 200. Ruff clean for frontend files.

## ROUND 4 (started 2026-11-24; Nick: "don't ask for my approval", use researcher+backend+frontend)
Scope: (1) REAL DELETE for tasks, grocery, meals, bills, notes, expenses, templates, subtasks + purge archived (overrides the old no-delete decision; contract extended in core/repo.py; supabase/migrations/0005_allow_delete.sql must drop forbid_delete triggers + add delete policies + grant delete). (2) Phone layout fixes: Nick/Natalie/priority boxes overflow, mushy visuals. (3) Much richer modern UI (webpage "too basic"). (4) More features per researcher's docs/research_r4.md. No push, no real Supabase, no commits without Nick.
- 2026-11-24 backend round 4 (delete) DONE: delete_task/subtask/grocery/checked_grocery/meal/bill/note/expense/template + purge_archived in sqlite_repo + supabase_repo (SQLite no_delete triggers now dropped, also on old dev DBs); supabase/migrations/0005_allow_delete.sql written (NOT run; Nick pastes after 0001-0004: drops delete triggers, member-only delete policies, grants delete, subtasks FK cascades; truncate stays blocked). Old no-delete tests removed; new tests/test_delete_{sqlite,supabase}.py; 369 pytest pass, ruff clean.
- 2026-11-24 frontend R4 wave A: phone-first compact UI (bottom tab bar Today/Tasks/Grocery/Agenda/More, More hub page, no sidebar), overflow fixes (no element wider than viewport at 360/375/414, verified in Playwright), design-system CSS refresh, delete-forever popovers (confirm_delete in ui/common.py) on tasks/subtasks/grocery(+checked)/meals/bills/notes/expenses/templates + Archive per-item and purge; signed-out nav now registers every url_path (ui/nav.py) so refresh no longer gives Page not found; delete methods added to tests/ui_fake.py.
- 2026-11-24 backend round 4 B1-B5 DONE (both repos + tests/ui_fake.py): core/stats points_by_person/streak_days/weekly_leader; list_activity; search (rules.sanitize_search strips , ( ) * % _ \ "); bulk_* (max 50), undo_complete, restore_meal/bill/note/expense/template; events (rules.event_occurrences, Feb29->Feb28, capped 400), goals + goal_moves (rules.goal_pace), prefs (update-then-insert, per user); export + purge_archived cover events/goals/goal_moves; supabase/migrations/0006_round4.sql written (NOT run; Nick pastes after 0005). Tests: test_round4_{logic,sqlite,supabase}.py; 452 pytest pass. ruff: backend files clean; remaining E501/S101 are in frontend files (ui/common.py, ui/theme.py, ui/state.py, views/events.py).
- 2026-11-24 frontend wave B: Today v2 (hero streak/points, tiles, pins, coming up, recent, goal), quick-add dialog, bulk select + undo bar, pages Calendar/Goals/Search/Activity, Look and feel prefs (accent/pins/start/compact), Stats points+streak; fixed card clipping (Streamlit markdown -1rem margin), width=stretch everywhere; Playwright overlap/clip checks clean at 360/375/390.
- 2026-11-24 backend grocery price DONE (both repos + tests/ui_fake.py): GroceryItem.price_cents everywhere, set_grocery_price (ValidationError for neg/>100M/non-int/bool, NotFoundError), update_grocery accepts price_cents, rules.clean_price_cents + rules.cart_total_cents(items); SQLite column + CHECK + ALTER migration for old dev DBs; supabase/migrations/0007_grocery_price.sql written (NOT run; Nick pastes after 0006; column-level update grant only). Tests: tests/test_grocery_price.py.
- 2026-11-24 backend restore DONE (both repos + tests/ui_fake.py): list_archived_items + restore_item for meal/bill/note/expense/template/event/goal/subtask (rules.ARCHIVED_SOURCES/archived_title_detail/money_text); restoring a subtask whose task is archived/deleted raises ValidationError. Grants checked: 'update (archived_at)' already granted on every table involved, so NO 0008 migration needed. Tests: tests/test_restore_item.py.
- 2026-11-24 frontend grocery+archive: Grocery cart prices (price box on checked rows via repo.set_grocery_price, sticky fixed 'In cart: N items $X / M without price' bar above the tab bar using rules.cart_total_cents, totals in Archive/Delete checked text, duplicate adds always allowed with 'already on the list' note). Archive is always reversible: global fixed Undo bar (~90s, any page) after archiving task/bulk tasks/subtask/grocery checked/meal/bill/note/expense/template/event; Tasks page 'Archived (N)' section with Restore; Archive page new 'Everything else' tab (list_archived_items, Restore via restore_item + confirmed Delete forever for every ArchivedKind); confirmations reworded. Playwright 360/390 no overlap/overflow. Tests added in tests/test_ui_round3.py; tests/ui_fake.py archive_* now keep archived rows. 500 pytest pass, ruff clean.

## ROUND 5 (2026-12-02, from git history; was not logged at the time)
Planner redesign (week strip + progress ring on Today), new 5-item nav (Today / Tasks / Grocery / Calendar / More) as a sidebar on desktop and a slim right-hand rail with a round "+" on phones, new quick-add sheet (chips + live parser preview + "add and add another"), Woolworths-style grocery (aisle pills, product grid, trolley, cart bar, green accent on grocery pages only).

## ROUND 6: UI audit and polish (2026-12-06; frontend only, nothing pushed, nothing committed)
Scope: look and feel, UX, accessibility, small functional upgrades. No routes, data, repo contract or migrations touched. Done by the PM directly (no subagents).
- New CSS layer `ui/polish.css`, appended after `ui/theme.css` by `ui/theme.py`. theme.css starts with the Google Fonts `@import` (Fraunces display + Figtree body, display=swap, system fallbacks). Palette: warm paper + ink + clay accent (light and dark tokens). The stored accent key for the default is still `teal` (DB constraint); Settings labels it "Clay".
- Accessibility: visible focus rings (buttons, links, summaries, radios, tabs, checkboxes, switches, input wrappers), AA contrast for text, badges, avatars, gradient buttons, grocery green, danger button (all asserted in tests/test_theme_css.py), `role=heading` on section titles, `role=progressbar` on the ring, reduced motion honoured, forced-colors fallback, pills/tabs ~42px tall.
- UX: branded login + "Signing in..." spinner + field-specific errors; Tasks filters on one row, "N matches for 'x'" and a "No task matches" state; Meals marks today; cart bar total on two lines; quick-add sheet shows the repository's specific failure reason (was a generic message) and labels its live preview; solid red "Yes, delete forever"; slim top loading bar while a rerun is in flight.
- LESSONS (all cost real debugging time; do not relearn):
  1. Streamlit renders dialogs (`stDialog`) and popovers OUTSIDE `.stApp`. Widget rules scoped with `.stApp ...` silently miss the quick-add sheet and every popover. polish.css scopes with `:is(.stApp, [data-testid="stDialog"], [data-baseweb="popover"])`.
  2. In this Streamlit build: pills/segmented controls are `button[role="radio"][aria-checked]` (no data-testid); tabs are `div[data-testid="stTab"][role="tab"]`; form submits are `stBaseButton-primaryFormSubmit` (use `^=` prefix match, `="stBaseButton-primary"` misses them, which made every form button white-on-light-orange in dark mode); text inputs wrap in `stTextInputRootElement` (no data-baseweb).
  3. `rem` is 15px here (config baseFontSize), so 2.5rem is 37.5px.
  4. theme.css is read once at import: restart the Streamlit server to see CSS edits.
  5. A generic "markdown text = body font" rule out-ranks headings and `.hh-*` display text unless they get one more step of specificity (two override rules exist for this).
  6. Any contrast script must skip gradient buttons (it reads them as white-on-cream); tests/test_theme_css.py covers those pairs numerically instead.
- Verified in a real browser (Playwright, dev mode) at 390 and 1280-1440 wide, light and dark, all 13 pages: no horizontal overflow, contrast audit clean, keyboard focus visible, reduced-motion switches animation off.
- Still open / ideas: merge the five stacked CSS layers into one; bundle the fonts instead of loading them from Google; Settings accent control could show colour swatches; Today could take a real "add" CTA inside empty states.

## ROUND 7 - shortcuts and visibility (frontend only, no migrations)
- Task cards: first line of notes shown under the title; "Move to Today / Tomorrow / Next week" chips inside the card.
- Overdue groups (Tasks + Today): "Move all N to today" behind a confirm (bulk_update_tasks, max 50).
- Tasks page: Due filter pills with live counts (only buckets that have tasks); hidden in the Done view.
- Empty states now have a real button that opens quick add on the right tab (`quick_dialog.cta`).
- Grocery: "Copy list as text" (unchecked items by aisle, `views.grocery.list_as_text`).
- Meals: "Repeat last week (N)" with confirm; skips meals already planned (`grouping.plan_meal_copy`).
- Today: two columns on desktop (tasks left, dinner/coming up/recent right); stacks under 900px.
- APP_VERSION = "r7-shortcuts". Tests: tests/test_round7_logic.py, tests/test_ui_round7.py.
- Lesson: AppTest ButtonGroup.set_value takes the option *value* (e.g. "overdue"), not the formatted label; tests pin core.clock.today() to 2025-01-01.
