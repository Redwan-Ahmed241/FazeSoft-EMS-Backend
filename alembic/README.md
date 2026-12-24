# Database migrations (Alembic)

Schema changes live in `alembic/versions/` as numbered revisions. The database
URL comes from `DATABASE_URL` in app settings and is never stored in `alembic.ini`.

## A new, empty database

Run one command. Revision `0001` creates every table, enum and index that is missing, plus
the `auth` schema and a minimal `auth.users` on a plain Postgres (Supabase already has it):

```
alembic upgrade head
python -m scripts.seed_roles      # roles and permissions, once
```

## An existing database that has never run Alembic (production)

Do not stamp it. Run the revisions: every one is safe to repeat, and `0001` skips each table
that already exists.

## Deploying: two steps

`task.assigned_to` is retired in two steps, so app instances still running the old code never
hit a missing column. `.github/workflows/migrate-production.yml` does both:

1. **On every push to `main`:** `alembic upgrade 0009`. Additive only. It adds the RBAC
   columns, `task.team_id`, the `In Review` status, `task_assignee` (backfilled from
   `task.assigned_to`), indexes, `permission.name`, and makes sure the CTO holds
   `manage_roles` and `view_roles`. `task.assigned_to` stays, but becomes optional.
2. **By hand, once Vercel serves the new code:** Actions -> *Migrate production database* ->
   *Run workflow* with target `head`. This re-runs the backfill, checks no assignment is
   missing, drops `task.assigned_to` (`0011`), then applies `0012`-`0015`. If an assignment is
   missing it stops with an error and drops nothing.

Tick `seed_roles` on that run only when you want the grants in `scripts/seed_roles.py`
applied. The seed re-adds any grant an admin removed since the last run.

Every revision is idempotent, so a database where the old `scripts/` versions
already ran is safe to upgrade.

## Irreversible or lossy steps

- `0001`, `0003`, `0008`, `0012`, `0013`, `0015` downgrades do nothing: those objects existed
  on production before Alembic, so undoing them would damage it.
- `0004`: Postgres cannot remove an enum value, so its downgrade does nothing.
- `0006` and `0011` downgrades keep only the earliest assignee of a task that has several.
- `0009` downgrade does nothing (the `manage_roles` grants stay).
- `0014` drops `project_env` and its content if it exists (the feature was removed). Its
  downgrade recreates nothing.

## If an index build fails (0007)

A failed `CREATE INDEX CONCURRENTLY` leaves an INVALID index. Find it with:

```sql
SELECT indexrelid::regclass FROM pg_index WHERE NOT indisvalid;
```

A failed build also stops the revision, so the database stays at `0006`. Drop
the index (`DROP INDEX CONCURRENTLY <name>;`) and run `alembic upgrade 0007`
again.
