"""
app/core/config.py — Centralized configuration management using Pydantic Settings.
"""
import os
from typing import List, Optional
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    PROJECT_NAME: str = "HireMate API"
    VERSION: str = "1.0.0"
    API_V1_STR: str = "/api/v1"
    
    # Environment & Auth
    SECRET_KEY: str = "change-me-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    
    # Database & Integration
    DATABASE_URL: Optional[str] = None
    GROQ_API_KEY: Optional[str] = None
    BACKEND_URL: str = "https://faze-soft-ems-backend.vercel.app"
    FRONTEND_URL: str = "http://localhost:5173"
    
    # SMTP / Email Configuration
    SMTP_HOST: Optional[str] = None
    SMTP_PORT: int = 587
    SMTP_USER: Optional[str] = None
    SMTP_PASSWORD: Optional[str] = None
    SMTP_FROM_EMAIL: Optional[str] = None
    SMTP_FROM_NAME: str = "FazeMate Recruitment Team"
    SMTP_TLS: bool = True
    SMTP_SSL: bool = False
    RESEND_API_KEY: Optional[str] = None
    RESEND_FROM_EMAIL: str = "onboarding@resend.dev"
    
    # CORS
    CORS_ORIGINS: List[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:3001",
        "https://faze-soft-ems.vercel.app",
        "https://faze-soft-ems-backend.vercel.app",
        "https://fazesoft.com",
        "https://www.fazesoft.com",
    ]

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )


settings = Settings()

if settings.DATABASE_URL and (
    settings.SECRET_KEY == "change-me-in-production" or len(settings.SECRET_KEY) < 32
):
    raise RuntimeError("SECRET_KEY must be set to a random value of at least 32 characters.")
