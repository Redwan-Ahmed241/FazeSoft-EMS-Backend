---
name: fazesoft-ems-backend
description: How to work safely in the FazeSoft EMS / HireMate FastAPI backend (SQLAlchemy async, Supabase Postgres, Alembic, Vercel). Use when writing, fixing, reviewing or testing code in this repository: endpoints, services, models, permissions, queries or migrations.
---

# Working in the FazeSoft EMS backend

`CONTRIBUTING.md` holds the full rules for human contributors. This skill is the short version for an agent, plus the traps that are easy to fall into in this codebase. When the two disagree, `CONTRIBUTING.md` wins.

## Ground rules
- **Never read, print or edit `.env`**, and never put a connection string, key or token in code, `alembic.ini`, tests, docs or command output.
- **Never run anything against the real database** (`alembic upgrade`, `scripts/*.py`, seeders) unless the user asks for that exact command.
- Make the smallest change that solves the task. Don't reformat or refactor unrelated code. Ask when a decision belongs to the user, such as API contract changes, behaviour changes or data loss.
- Commit or push only when asked.

## Commands
Use the project venv. The system Python doesn't have the dependencies.

```bash
./venv/Scripts/python.exe -m unittest discover -s tests -t tests      # tests (no DB needed)
./venv/Scripts/alembic.exe upgrade head --sql                         # render migration SQL offline
./venv/Scripts/python.exe -c "import app.main"                        # import check
```

For offline checks, supply dummy settings instead of reading `.env`:
`DATABASE_URL=postgresql+asyncpg://dummy:dummy@localhost:5432/dummy SECRET_KEY=offline-render-only-0123456789abcdef0123456789`

The tests import each other as top-level modules (`from test_security import ...`). That's why `-s tests -t tests` is needed.

## Architecture in one breath
`app/api/v1/routers/*` (thin HTTP) → `app/services/*` (logic and queries, raises `HTTPException`) → `app/models/*` (SQLAlchemy) with `app/schemas/*` (Pydantic). Each router is mounted twice, under `/api/v1` and the legacy `/api` (`app/main.py`). Register new routers the same way.

## Conventions to follow
- **JSON is `snake_case`**, with no aliases. **Return resources bare**, with no `{success, message, data}` envelope. Lists are arrays, and deletes return `{"count": n}`.
- **Every route sets `response_model`.**
- **Auth only through `app/core/auth.py`:** `get_current_user`, `require_internal` (any employee), `require_staff` / `is_staff` (HR or admin), `require_admin`, `require_permission("x")`, `has_permission(user, "x", db)`, `require_verified`. Never write your own `Permission`/`RolePermission`/`UserRole` join for an access check. `require_role_and_permission` (used by client_router) is the one deliberate exception.
- **Project-scoped endpoints** call `ProjectService.ensure_project_related(project_id, user, db)`. It returns 404 if the project doesn't exist and 403 if the user isn't related to it.
- **Updates** use `model_dump(exclude_unset=True)`, pop protected fields, and skip `None` on `NOT NULL` columns. Only nullable columns, like `task.team_id`, accept `null`.
- **Queries:** no query inside a loop. Use `selectinload`, joins or one bulk `IN`. New list endpoints get a `limit` with a stable `order_by`. Parameterized SQL only.
- **Schema changes only through Alembic** (`alembic/versions/NNNN_*.py`, see `alembic/README.md`). Make them idempotent (`IF NOT EXISTS`), add a nullable column, then backfill, then `NOT NULL`, use `CREATE INDEX CONCURRENTLY` / `ADD VALUE` inside `autocommit_block()`, drop columns over two deploys, and write an honest `downgrade()`.

## Traps in this codebase
- **`Task.assigned_to` is a `@property`**, not a column. It lists `TaskAssignee.user_id`. You can't filter on it in SQL. Use `Task.task_id.in_(select(TaskAssignee.task_id).where(TaskAssignee.user_id == ...))`.
- **`user.role_names`** is a lowercase `frozenset` set by `get_current_user`. Compare exact names (`"cto"`, `"hr"`), never substrings.
- **`Permission` has both `name` and `perm_desc`.** Match on both, as `has_permission` does (`name == p OR trim(perm_desc) == p`). Some databases only gained `name` through migration `0008`.
- **Users live in Supabase `auth.users`**, mapped by `app/models/user.py`. New users get the `Candidate` role from a database trigger (`on_auth_user_created`). The `on_user_role_changed` trigger keeps `raw_app_meta_data.role` in sync with role changes.
- **Database engine:** Supabase pooler plus Vercel means `NullPool` and asyncpg's statement cache disabled (`app/core/database.py`). Don't "optimise" those settings back.
- **`docs/Ar_docs/` is gitignored**, so ripgrep-based search skips it. Read those files directly by path.
- **Lists are paged** with `app/core/pagination.py` (`Page`, `page_params`). A new list endpoint takes `page: Page = Depends(page_params)` and calls `page.apply(stmt)` after an `order_by` that ends in a unique column. Small fixed lists (roles, jobs, clients, teams, notes, submissions per task) are not paged yet.

## Before you say a change is done
1. The changed modules import cleanly (`import app.main`).
2. The test suite has no new failures compared with before your change. Check failures against the last commit, so you don't blame the change for problems that were already there.
3. A grep confirms no leftover references to anything you renamed or removed.
4. For migrations, `alembic upgrade head --sql` renders, and `alembic heads` shows a single head.
5. Report what you ran and what you didn't. Say plainly that nothing was run against the real database.
