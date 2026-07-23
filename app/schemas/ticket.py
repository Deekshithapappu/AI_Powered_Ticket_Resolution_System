from pydantic import BaseModel, ConfigDict
from datetime import datetime
from typing import Optional, List
from app.schemas.user import UserResponse, DepartmentResponse

class TicketAttachmentResponse(BaseModel):
    id: int
    ticket_id: int
    uploaded_by_id: int
    file_name: str
    file_path: str
    content_type: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

class TicketCommentBase(BaseModel):
    content: str

class TicketCommentCreate(TicketCommentBase):
    pass

class TicketCommentResponse(TicketCommentBase):
    id: int
    ticket_id: int
    author_id: int
    author: UserResponse
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

class TicketBase(BaseModel):
    title: str
    description: str

class TicketCreate(TicketBase):
    department_id: int
    priority: Optional[str] = None  # If not provided, we will predict it using AI

class TicketUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    priority: Optional[str] = None
    status: Optional[str] = None
    department_id: Optional[int] = None
    assigned_engineer_id: Optional[int] = None

class TicketResponse(TicketBase):
    id: int
    priority: str
    status: str
    priority_is_ai: bool
    creator_id: int
    creator: UserResponse
    assigned_engineer_id: Optional[int] = None
    assigned_engineer: Optional[UserResponse] = None
    department_id: int
    department: DepartmentResponse
    created_at: datetime
    updated_at: datetime
    comments: List[TicketCommentResponse] = []
    attachments: List[TicketAttachmentResponse] = []

    model_config = ConfigDict(from_attributes=True)
