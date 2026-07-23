import os
import shutil
from fastapi import UploadFile
from datetime import datetime
from app.core.config import settings

def save_upload_file(upload_file: UploadFile) -> str:
    """Saves an uploaded file to the configured uploads folder and returns the relative path."""
    # Ensure directory exists
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    
    # Generate unique filename using timestamp
    timestamp = datetime.utcnow().strftime("%Y%m%d%H%M%S")
    clean_filename = f"{timestamp}_{os.path.basename(upload_file.filename)}"
    file_path = os.path.join(settings.UPLOAD_DIR, clean_filename)
    
    # Write to local storage
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(upload_file.file, buffer)
        
    # Return normalized relative path
    relative_path = os.path.join("static", "uploads", clean_filename).replace("\\", "/")
    return relative_path
