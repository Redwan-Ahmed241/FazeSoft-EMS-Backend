"""
app/api/v1/routers/resume_router.py — Resume upload & parsing endpoint.
"""
import logging

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, status
from fastapi.concurrency import run_in_threadpool

from sqlalchemy.ext.asyncio import AsyncSession

from app.core import rate_limit
from app.core.auth import require_verified
from app.core.database import get_db

from app.core.config import settings
from app.services.resume_parser import parse_resume

logger = logging.getLogger("hiremate.resume")

MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB
ALLOWED_EXTENSIONS = {"pdf", "docx", "doc", "json"}

router = APIRouter(
    prefix="/resumes",
    tags=["Resume Parsing"],
    dependencies=[Depends(require_verified)],
)


async def _limit_parsing(user=Depends(require_verified), db: AsyncSession = Depends(get_db)):
    await rate_limit.hit(db, f"resume:{user.id}", 30, 3600)


@router.post("/parse",
    dependencies=[Depends(_limit_parsing)],
)
async def parse_resume_endpoint(file: UploadFile = File(...)):
    """
    Upload a resume file (PDF, DOCX, or JSON) and get structured data back.
    """
    if not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No filename provided.",
        )

    ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Unsupported file type '.{ext}'. Accepted: {', '.join('.' + e for e in ALLOWED_EXTENSIONS)}",
        )

    # One byte past the limit detects oversize without loading the whole upload.
    file_bytes = await file.read(MAX_FILE_SIZE + 1)

    if len(file_bytes) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="File too large. Maximum: 10 MB.",
        )

    if len(file_bytes) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )

    groq_api_key = settings.GROQ_API_KEY

    try:
        parsed_data = await run_in_threadpool(
            parse_resume,
            file_bytes=file_bytes,
            filename=file.filename,
            groq_api_key=groq_api_key,
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(e),
        )
    except Exception:
        logger.exception("Resume parsing failed")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Resume parsing failed.",
        )

    return parsed_data
