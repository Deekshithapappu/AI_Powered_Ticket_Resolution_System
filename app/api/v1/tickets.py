from fastapi import APIRouter, Depends, HTTPException, status, File, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional

from app.database.session import get_db
from app.models.user import User
from app.schemas.ticket import (
    TicketCreate, TicketResponse, TicketUpdate, 
    TicketCommentResponse, TicketCommentCreate, TicketAttachmentResponse
)
from app.services.ticket_service import TicketService
from app.api.deps import get_current_user, RoleChecker
from app.utils.file_store import save_upload_file

router = APIRouter()

# Role limits
admin_or_engineer = RoleChecker(["Administrator", "Support Engineer"])
auth_required = get_current_user

@router.post("/", response_model=TicketResponse, status_code=status.HTTP_201_CREATED)
async def create_ticket(
    ticket_in: TicketCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(auth_required)
):
    """Raise a new support ticket. Employees can raise for their departments."""
    return await TicketService.create_ticket(db, ticket_in, current_user)


@router.get("/", response_model=List[TicketResponse])
async def list_tickets(
    status: Optional[str] = None,
    priority: Optional[str] = None,
    department_id: Optional[int] = None,
    assigned_engineer_id: Optional[int] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(auth_required)
):
    """List tickets with optional filters. Employees only see their own tickets."""
    return await TicketService.get_tickets(
        db=db,
        current_user=current_user,
        status_filter=status,
        priority_filter=priority,
        department_filter=department_id,
        assigned_engineer_filter=assigned_engineer_id
    )


@router.get("/{ticket_id}", response_model=TicketResponse)
async def get_ticket(
    ticket_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(auth_required)
):
    """Retrieve ticket details by ID. Restricted to owner, engineers, or admins."""
    return await TicketService.get_ticket(db, ticket_id, current_user)


@router.put("/{ticket_id}", response_model=TicketResponse)
async def update_ticket(
    ticket_id: int,
    ticket_in: TicketUpdate,
    resolution: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(auth_required)
):
    """Update ticket properties. Enforces lifecycle security and logs updates."""
    return await TicketService.update_ticket(
        db=db,
        ticket_id=ticket_id,
        ticket_in=ticket_in,
        current_user=current_user,
        resolution=resolution
    )


@router.post("/{ticket_id}/assign", response_model=TicketResponse)
async def assign_ticket(
    ticket_id: int,
    engineer_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(admin_or_engineer)
):
    """Assign ticket to a support engineer. Changes status to Assigned."""
    return await TicketService.assign_ticket(
        db=db,
        ticket_id=ticket_id,
        engineer_id=engineer_id,
        current_user=current_user
    )


@router.put("/{ticket_id}/status", response_model=TicketResponse)
async def update_ticket_status(
    ticket_id: int,
    status_name: str,
    resolution: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(auth_required)
):
    """Quick endpoint to transition ticket status (e.g. In Progress, Resolved)."""
    ticket_update = TicketUpdate(status=status_name)
    return await TicketService.update_ticket(
        db=db,
        ticket_id=ticket_id,
        ticket_in=ticket_update,
        current_user=current_user,
        resolution=resolution
    )


@router.post("/{ticket_id}/comments", response_model=TicketCommentResponse, status_code=status.HTTP_201_CREATED)
async def add_comment(
    ticket_id: int,
    comment_in: TicketCommentCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(auth_required)
):
    """Add a text comment/update to a ticket. Triggers notifications."""
    return await TicketService.add_comment(
        db=db,
        ticket_id=ticket_id,
        comment_in=comment_in,
        author=current_user
    )


@router.post("/{ticket_id}/attachments", response_model=TicketAttachmentResponse, status_code=status.HTTP_201_CREATED)
async def upload_attachment(
    ticket_id: int,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(auth_required)
):
    """Upload a screenshot or log file and attach it to a ticket."""
    relative_path = save_upload_file(file)
    return await TicketService.add_attachment(
        db=db,
        ticket_id=ticket_id,
        file_name=file.filename,
        file_path=relative_path,
        content_type=file.content_type,
        uploaded_by=current_user
    )
