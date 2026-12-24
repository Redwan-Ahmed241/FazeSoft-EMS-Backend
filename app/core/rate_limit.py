"""
app/core/rate_limit.py — fixed-window counter in Postgres.

In the database rather than memory: serverless instances do not share memory.
Needs the rate_limit table (alembic/versions/0012_legacy_script_objects.py).
"""
from fastapi import HTTPException, Request, status
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

_HIT = text("""
    INSERT INTO public.rate_limit AS r (key, window_start, hits)
    VALUES (:key, now(), 1)
    ON CONFLICT (key) DO UPDATE SET
        hits = CASE WHEN r.window_start < now() - make_interval(secs => :window)
                    THEN 1 ELSE r.hits + 1 END,
        window_start = CASE WHEN r.window_start < now() - make_interval(secs => :window)
                            THEN now() ELSE r.window_start END
    RETURNING hits
""")


def client_ip(request: Request) -> str:
    # Vercel overwrites these headers. Behind another proxy, check that it does too.
    forwarded = request.headers.get("x-real-ip") or request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


async def hit(db: AsyncSession, key: str, limit: int, window: int) -> None:
    """Count one attempt; raise 429 once `limit` is passed inside `window` seconds."""
    hits = (await db.execute(_HIT, {"key": key, "window": window})).scalar_one()
    await db.commit()
    if hits > limit:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Too many attempts. Please wait and try again.",
            headers={"Retry-After": str(window)},
        )
