import os
from pydantic import Field
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    PROJECT_NAME: str = "AI-Powered Employee Ticket Resolution System"
    API_V1_STR: str = "/api/v1"
    
    # JWT Settings
    SECRET_KEY: str = os.getenv("SECRET_KEY", "super-secret-dev-key-change-in-production-1234567890")
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7 days
    
    # Database Settings
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL", 
        "sqlite+aiosqlite:///./ticket_system.db"
    )
    
    # Storage Settings
    UPLOAD_DIR: str = os.getenv("UPLOAD_DIR", "./static/uploads")
    
    # AI Settings
    MODEL_DIR: str = os.getenv("MODEL_DIR", "./app/ai/models")
    MODEL_PATH: str = os.path.join(MODEL_DIR, "priority_classifier.joblib")
    VECTORIZER_PATH: str = os.path.join(MODEL_DIR, "vectorizer.joblib")
    
    class Config:
        env_file = ".env"
        case_sensitive = True

settings = Settings()
