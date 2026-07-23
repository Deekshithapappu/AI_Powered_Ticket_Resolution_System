import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from app.core.config import settings
from app.database.base import Base
from app.database.session import engine, SessionLocal
from app.database.init_db import init_db
from app.api.v1 import router as api_v1_router
from app.ai.train import train_model

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan context manager handling database setup, seeding, and AI model training on startup."""
    # 1. Initialize Database Tables (Sqlite or Postgres)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        
    # 2. Seed Database Lookup values and Admin accounts
    async with SessionLocal() as db:
        await init_db(db)
        
    # 3. Train AI classification model if not already present
    if not os.path.exists(settings.MODEL_PATH) or not os.path.exists(settings.VECTORIZER_PATH):
        print("AI model not found. Training priority classifier model...")
        train_model()
    else:
        print("AI priority classifier model loaded successfully.")
        
    yield
    
    # Clean up operations on shutdown (if any)
    await engine.dispose()

app = FastAPI(
    title=settings.PROJECT_NAME,
    description="An enterprise-grade support ticket management backend featuring automated priority prediction and similar ticket recommendations.",
    version="1.0.0",
    lifespan=lifespan
)

# CORS middleware configurations
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static folder for screenshots/file uploads
os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
app.mount("/static", StaticFiles(directory="static"), name="static")

# Register API routers
app.include_router(api_v1_router, prefix=settings.API_V1_STR)

@app.get("/", tags=["root"])
async def root():
    """Welcome route serving the main Employee Portal user interface website."""
    return FileResponse("static/index.html")
