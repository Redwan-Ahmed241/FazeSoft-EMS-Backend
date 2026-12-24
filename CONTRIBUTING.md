# Contributing to FazeSoft EMS Backend

This is the FastAPI backend for the FazeSoft EMS / HireMate dashboard. It runs on Vercel and stores data in Supabase Postgres. This guide covers how to set up, how the code is laid out, and the rules a change must follow before it is merged.

Code review checks changes against this file. If a rule here is wrong or missing, fix the rule in its own pull request.

---

## 1. Setup

Requirements: Python 3.12 and access to a Supabase (Postgres) project.

```bash
python -m venv venv
venv\Scripts\activate            # Windows  (macOS/Linux: source venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env           # then fill in the values
uvicorn app.main:app --reload --port 8000
```

- API docs: http://localhost:8000/docs
- Required settings: `DATABASE_URL` (`postgresql+asyncpg://...`) and `SECRET_KEY`. Everything else in `app/core/config.py` has a default.
- **A new database:** `alembic upgrade head`, then `python -m scripts.seed_roles`. Nothing else. (See `alembic/README.md`.)
- `SETUP.md` is older than the current layout. Where it disagrees with this file (for example `backend/`, `python migrate.py` or `uvicorn main:app`), follow this file.

**Never commit `.env`**, and never commit keys, passwords or connection strings anywhere: not in code, `alembic.ini`, tests or docs.

---

## 2. How the code is laid out

```
app/
  main.py               FastAPI app, CORS, router registration
  core/                 config, database engine, auth + RBAC, rate limiting
  api/v1/routers/       HTTP layer: one file per area, thin
  services/             business logic and queries: one class per area
  models/               SQLAlchemy models (tables)
  schemas/              Pydantic request/response models
alembic/                database migrations (the only way to change the schema)
scripts/                one-off operational scripts (seeding, triggers)
tests/                  unittest suite
```

**Layering:** router → service → model.
- A router handles HTTP only: path and body parsing, auth dependencies, `response_model` and status code. It calls a service.
- A service holds the logic and the queries, and raises `HTTPException` with a clear status and message.
- Don't put queries in routers when a service method can own them.

Every router is mounted under both `/api/v1/...` and the legacy `/api/...` (see `app/main.py`). New routers must be registered the same way, so both paths keep working.

---

## 3. Coding standards

### 3.1 API contract
- **JSON fields use `snake_case`** in requests and responses, such as `user_id`, `role_id` and `team_id`. No camelCase and no aliases.
- **Return the resource directly.** Don't wrap it: no `{success, message, data}` envelope. A list endpoint returns a JSON array. A delete that reports how many rows went returns `{"count": n}`.
- **Always set `response_model`** on the route, and use a schema from `app/schemas/`.
- **Status codes:** `201` for creates, `404` when the target doesn't exist, `403` for "exists but you may not", `409` for duplicates or a wrong state, `422` for invalid input (Pydantic does this for you).
- **Updates (PATCH/PUT)** read `payload.model_dump(exclude_unset=True)`, so only the fields the client sent change. A `null` for a `NOT NULL` column is skipped. Only nullable columns, such as `task.team_id`, can be cleared with `null`. Never let a client set protected fields (`*_id` owners, `created_at` and similar). Pop them before applying the update.

### 3.2 Auth and permissions
All access checks go through `app/core/auth.py`. **Never write your own role or permission query** in a router or service.

| Need | Use |
|---|---|
| Logged in | `Depends(get_current_user)` |
| Any employee (not a self-registered candidate) | `Depends(require_internal)` |
| HR or admin | `Depends(require_staff)` / `is_staff(user)` |
| Admin (admin, CTO, head of operations) | `Depends(require_admin)` |
| Role grants a permission | `Depends(require_permission("name"))` |
| Same check inside a service, e.g. "staff OR has permission" | `await has_permission(user, "name", db)` |
| Applicant must have verified their email | `Depends(require_verified)` |

- Role checks use `user.role_names`, a lowercase `frozenset` loaded per request. Compare exact names. Never use substring matching.
- **Project-scoped access** goes through `ProjectService.ensure_project_related(project_id, user, db)`. It returns 404 if the project doesn't exist and 403 if the user isn't the CTO, the project's manager, or a member of one of its teams. Every endpoint under `/projects/{project_id}/...` must call it, or a stricter check.
- Permissions are computed per request. Never put them in the JWT or a cache, where they would go stale after a role change.

### 3.3 Queries
- **No queries inside loops (N+1).** Load related rows with `selectinload(...)`, a join, or one bulk `IN (...)` query, then build the response in memory.
- **List endpoints must be bounded.** Add `page: Page = Depends(page_params)` (`app/core/pagination.py`: default 200, max 500) to the route, pass it to the service, and call `page.apply(stmt)` on a query whose `order_by` ends in a unique column (e.g. `Task.task_id`), so pages don't overlap or skip rows.
- Filter on indexed columns, and add an index in a migration when a new query needs one.
- `Task.assigned_to` is a Python property, not a column. To filter by assignee, use the `TaskAssignee` table, e.g. `Task.task_id.in_(select(TaskAssignee.task_id).where(...))`.
- Keep transactions short. Don't call email or AI services between a write and its `commit()`. Use `BackgroundTasks` for those.
- Only parameterized SQL: the SQLAlchemy expression API or `text()` with bound parameters. Never build SQL with f-strings from input.

### 3.4 General
- Prefer small, focused changes. Don't reformat or refactor unrelated code in the same pull request.
- Delete dead code instead of leaving duplicates. A second copy of a helper is a bug waiting to happen.
- Don't log secrets, tokens, passwords or personal data.

---

## 4. Database changes (Alembic)

The schema changes **only** through Alembic revisions in `alembic/versions/`. Don't add new `scripts/*.py` files that alter tables. `alembic/README.md` describes the first-time setup, the deploy order, and which revisions can't be undone.

```bash
alembic revision -m "short_description"   # new file in alembic/versions/
alembic upgrade head --sql                 # review the SQL offline first
alembic upgrade head                       # apply (DATABASE_URL comes from .env)
```

Rules for every migration:
1. **One concept per revision**, numbered in sequence (`0016_...`), with a correct `down_revision`.
2. **Safe to run twice:** use `IF NOT EXISTS` / `IF EXISTS`.
3. **Adding a required column takes three steps:** add it nullable, backfill it, then `SET NOT NULL`. A large backfill goes in its own revision or script.
4. **Indexes on live tables** use `CREATE INDEX CONCURRENTLY` inside `op.get_context().autocommit_block()`. Do the same for `ALTER TYPE ... ADD VALUE`.
5. **Dropping or renaming takes two deploys.** First ship code that no longer uses the column, then drop it in a later revision.
6. **Write a real `downgrade()`.** If a step can't be undone, or loses data, say so in the file and in the pull request.
7. Never put a database URL in `alembic.ini`. `alembic/env.py` reads it from settings.

When you change a model in `app/models/`, ship the matching migration in the same pull request.

---

## 5. Tests

```bash
python -m unittest discover -s tests -t tests
```

- The suite runs without a database. It mocks the session and overrides dependencies, so dummy `DATABASE_URL` and `SECRET_KEY` values are enough.
- **A bug fix comes with a test** that fails before the fix and passes after it.
- Test behaviour: status codes, who is allowed in, what is returned. Don't assert on internal calls.
- Every test must pass before a pull request is merged.

---

## 6. Git and pull requests

- **Branches:** `feat/<topic>`, `fix/<topic>` or `docs/<topic>`, cut from `main`.
- **Commits** follow [Conventional Commits](https://www.conventionalcommits.org): `type(scope): summary`, for example `fix(database): disable asyncpg statement cache`. The types are `feat`, `fix`, `docs`, `refactor`, `test` and `chore`.
- **Pull requests** target `main`. The description says:
  - what changed and why
  - any API contract change (the frontend must be updated in the same release)
  - any migration, with its deploy order and whether it can be undone
  - how you tested it
- Update `API_ENDPOINTS.md` when you add or change an endpoint.

### Checklist before opening a pull request
- [ ] Runs locally, and `/docs` shows the endpoints correctly.
- [ ] Tests pass, and the bug fix has a test.
- [ ] Access checks use `app/core/auth.py` helpers, and project routes call `ensure_project_related`.
- [ ] No N+1 queries. New lists are bounded.
- [ ] JSON is snake_case, and resources are returned without an envelope.
- [ ] Schema changes come with an Alembic revision that follows section 4.
- [ ] No secrets, `.env` or debug leftovers in the diff.
