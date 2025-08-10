from functools import lru_cache
from typing import List
from pydantic_settings import BaseSettings
from pydantic import validator
import os
from dotenv import load_dotenv

load_dotenv()


class Settings(BaseSettings):
    # Database
    database_url: str = "postgresql://postgres:password@localhost:5432/replicate_hub"
    test_database_url: str = "postgresql://postgres:password@localhost:5432/replicate_hub_test"
    
    # Redis
    redis_url: str = "redis://localhost:6379/0"
    
    # JWT
    secret_key: str = "your-secret-key-here-change-in-production"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    
    # Google Cloud Storage (Cloudflare R2)
    gcs_project_id: str = ""
    gcs_bucket_name: str = "replicate-hub-storage"
    gcs_credentials_file: str = ""  # Path to service account JSON file
    gcs_location: str = "us-central1"  # Default bucket location
    
    # Alternative: Use Application Default Credentials
    gcs_use_adc: bool = True  # Use Application Default Credentials
    
    # AI Provider APIs
    replicate_api_token: str = ""
    openai_api_key: str = ""
    huggingface_api_token: str = ""
    
    # CORS
    cors_origins: List[str] = ["http://localhost:3000", "http://localhost:5173"]
    
    # Application
    app_name: str = "Replicate Hub API"
    app_version: str = "0.1.0"
    debug: bool = True
    log_level: str = "info"
    
    # Celery
    celery_broker_url: str = "redis://localhost:6379/1"
    celery_result_backend: str = "redis://localhost:6379/2"
    
    # File Upload
    max_file_size_mb: int = 100
    allowed_file_types: List[str] = [
        "image/jpeg", "image/png", "image/webp", 
        "application/json", "text/plain"
    ]

    @validator("cors_origins", pre=True)
    def assemble_cors_origins(cls, v):
        if isinstance(v, str) and v.startswith("["):
            return eval(v)
        elif isinstance(v, str):
            return [i.strip() for i in v.split(",")]
        return v

    class Config:
        env_file = ".env"
        case_sensitive = False


@lru_cache()
def get_settings() -> Settings:
    return Settings()