# Database migrations (Alembic)

Schema changes live in `alembic/versions/` as numbered revisions. The database
URL comes from `DATABASE_URL` in app settings and is never stored in `alembic.ini`.

## First time on an existing database

The schema already exists, so mark it as the baseline. Nothing runs:

```
alembic stamp 0001
```

A database created fresh by `scripts/migrate.py` (`create_all`) already matches
the models. Mark it fully migrated with `alembic stamp head`.

## Deploying this branch: two deploys

`task.assigned_to` and the `manage_role` permission are retired over two
deploys, so app instances still running the old code never hit a missing column
or a missing permission.

1. **Deploy 1**, before or alongside the new app code:
   ```
   alembic upgrade 0009
   ```
   This adds the RBAC columns, `task.team_id`, the `In Review` status,
   `project_env` and `task_assignee` (backfilled), builds the indexes, adds
   `permission.name`, and grants `manage_roles` to every role holding
   `manage_role`. `task.assigned_to` stays, but becomes nullable.
2. **Deploy 2**, once every running instance is on the new code:
   ```
   alembic upgrade head
   ```
   This deletes the `manage_role` permission (`0010`), then re-runs the
   backfill, checks that no assignment is missing, and only then drops
   `task.assigned_to` (`0011`). If an assignment is missing it stops with an
   error and drops nothing.

Every revision is idempotent, so a database where the old `scripts/` versions
already ran is safe to upgrade.

## Irreversible or lossy steps

- `0004`: Postgres cannot remove an enum value, so its downgrade does nothing.
- `0005` downgrade deletes all project env content.
- `0006` and `0011` downgrades keep only the earliest assignee of a task that has several.
- `0009` downgrade does nothing (the `manage_roles` grants stay).
- `0010` downgrade is approximate: it re-grants `manage_role` to every role holding `manage_roles`.

## If an index build fails (0007)

A failed `CREATE INDEX CONCURRENTLY` leaves an INVALID index. Find it with:

```sql
SELECT indexrelid::regclass FROM pg_index WHERE NOT indisvalid;
```

A failed build also stops the revision, so the database stays at `0006`. Drop
the index (`DROP INDEX CONCURRENTLY <name>;`) and run `alembic upgrade 0007`
again.
