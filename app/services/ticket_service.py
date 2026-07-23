from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload
from fastapi import HTTPException, status
from typing import List, Optional
from datetime import datetime

from app.models.ticket import Ticket, TicketComment, TicketAttachment
from app.models.user import User, Role, Department
from app.models.knowledge import ResolvedKnowledgeBase
from app.schemas.ticket import TicketCreate, TicketUpdate, TicketCommentCreate
from app.services.log_service import log_service
from app.ai.model import predict_priority

class TicketService:
    @staticmethod
    async def create_ticket(
        db: AsyncSession, 
        ticket_in: TicketCreate, 
        creator: User
    ) -> Ticket:
        """Creates a ticket. Auto-predicts priority if not provided."""
        priority = ticket_in.priority
        priority_is_ai = False
        
        if not priority:
            priority = predict_priority(ticket_in.title, ticket_in.description)
            priority_is_ai = True
            
        # Create ticket
        db_ticket = Ticket(
            title=ticket_in.title,
            description=ticket_in.description,
            priority=priority,
            status="Open",
            priority_is_ai=priority_is_ai,
            creator_id=creator.id,
            department_id=ticket_in.department_id
        )
        db.add(db_ticket)
        await db.commit()
        await db.refresh(db_ticket)
        
        # Log activity
        await log_service.log_activity(
            db, 
            creator.id, 
            f"Created ticket: '{db_ticket.title}' with priority '{db_ticket.priority}' (AI predicted: {priority_is_ai})",
            db_ticket.id
        )
        
        # Reload with relationships
        query = (
            select(Ticket)
            .where(Ticket.id == db_ticket.id)
            .options(
                selectinload(Ticket.creator).selectinload(User.role),
                selectinload(Ticket.creator).selectinload(User.department),
                selectinload(Ticket.department),
                selectinload(Ticket.comments),
                selectinload(Ticket.attachments)
            )
        )
        res = await db.execute(query)
        return res.scalars().first()

    @staticmethod
    async def get_tickets(
        db: AsyncSession,
        current_user: User,
        status_filter: Optional[str] = None,
        priority_filter: Optional[str] = None,
        department_filter: Optional[int] = None,
        assigned_engineer_filter: Optional[int] = None
    ) -> List[Ticket]:
        """Lists tickets with filters. Users see only their own, Engineers/Admins see all."""
        query = (
            select(Ticket)
            .options(
                selectinload(Ticket.creator).selectinload(User.role),
                selectinload(Ticket.creator).selectinload(User.department),
                selectinload(Ticket.assigned_engineer).selectinload(User.role),
                selectinload(Ticket.assigned_engineer).selectinload(User.department),
                selectinload(Ticket.department),
                selectinload(Ticket.comments),
                selectinload(Ticket.attachments)
            )
            .order_by(Ticket.created_at.desc())
        )
        
        # Enforce role scoping: Employees see only their own tickets
        if current_user.role.name == "Employee":
            query = query.where(Ticket.creator_id == current_user.id)
            
        # Apply filters
        if status_filter:
            query = query.where(Ticket.status == status_filter)
        if priority_filter:
            query = query.where(Ticket.priority == priority_filter)
        if department_filter:
            query = query.where(Ticket.department_id == department_filter)
        if assigned_engineer_filter:
            query = query.where(Ticket.assigned_engineer_id == assigned_engineer_filter)
            
        result = await db.execute(query)
        return list(result.scalars().all())

    @staticmethod
    async def get_ticket(
        db: AsyncSession, 
        ticket_id: int, 
        current_user: User
    ) -> Ticket:
        """Retrieves a ticket by ID, validating user access."""
        query = (
            select(Ticket)
            .where(Ticket.id == ticket_id)
            .options(
                selectinload(Ticket.creator).selectinload(User.role),
                selectinload(Ticket.creator).selectinload(User.department),
                selectinload(Ticket.assigned_engineer).selectinload(User.role),
                selectinload(Ticket.assigned_engineer).selectinload(User.department),
                selectinload(Ticket.department),
                selectinload(Ticket.comments).selectinload(TicketComment.author).selectinload(User.role),
                selectinload(Ticket.comments).selectinload(TicketComment.author).selectinload(User.department),
                selectinload(Ticket.attachments)
            )
        )
        result = await db.execute(query)
        ticket = result.scalars().first()
        
        if not ticket:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, 
                detail="Ticket not found"
            )
            
        # Validate permissions
        if current_user.role.name == "Employee" and ticket.creator_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN, 
                detail="Access denied to this ticket"
            )
            
        return ticket

    @staticmethod
    async def update_ticket(
        db: AsyncSession,
        ticket_id: int,
        ticket_in: TicketUpdate,
        current_user: User,
        resolution: Optional[str] = None
    ) -> Ticket:
        """Updates a ticket, handling state transitions and logging."""
        ticket = await TicketService.get_ticket(db, ticket_id, current_user)
        
        # Employees can only update their own Open or Waiting tickets
        if current_user.role.name == "Employee":
            if ticket.status not in ["Open", "Waiting for Employee"]:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Cannot edit ticket in its current state"
                )
            # Employee cannot change assigned engineer or priority
            if ticket_in.assigned_engineer_id or ticket_in.priority:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Employees cannot reassign or change priority"
                )
        
        # Apply updates
        if ticket_in.title is not None:
            ticket.title = ticket_in.title
        if ticket_in.description is not None:
            ticket.description = ticket_in.description
        if ticket_in.department_id is not None:
            ticket.department_id = ticket_in.department_id
            
        # Admin / Engineer privileges
        if current_user.role.name in ["Administrator", "Support Engineer"]:
            if ticket_in.priority is not None:
                ticket.priority = ticket_in.priority
                ticket.priority_is_ai = False  # Overridden by human
            if ticket_in.assigned_engineer_id is not None:
                ticket.assigned_engineer_id = ticket_in.assigned_engineer_id
                
        # Status change logic
        if ticket_in.status is not None and ticket_in.status != ticket.status:
            old_status = ticket.status
            ticket.status = ticket_in.status
            
            # Log transition
            await log_service.log_activity(
                db,
                current_user.id,
                f"Updated ticket status from '{old_status}' to '{ticket.status}'",
                ticket.id
            )
            
            # Notifications
            if ticket.status == "Resolved":
                # Save to knowledge base if resolution is provided
                if resolution:
                    kb_entry = ResolvedKnowledgeBase(
                        ticket_id=ticket.id,
                        title=ticket.title,
                        description=ticket.description,
                        resolution=resolution
                    )
                    db.add(kb_entry)
                
                # Notify creator
                await log_service.create_notification(
                    db,
                    ticket.creator_id,
                    f"Your ticket '{ticket.title}' has been resolved. Resolution: {resolution or 'Check comments.'}",
                    ticket.id
                )
            elif ticket.status == "Assigned" and ticket.assigned_engineer_id:
                await log_service.create_notification(
                    db,
                    ticket.assigned_engineer_id,
                    f"You have been assigned to ticket '{ticket.title}'",
                    ticket.id
                )
            elif ticket.status == "Waiting for Employee":
                await log_service.create_notification(
                    db,
                    ticket.creator_id,
                    f"Engineer requires feedback on ticket '{ticket.title}'",
                    ticket.id
                )

        await db.commit()
        return await TicketService.get_ticket(db, ticket.id, current_user)

    @staticmethod
    async def assign_ticket(
        db: AsyncSession,
        ticket_id: int,
        engineer_id: int,
        current_user: User
    ) -> Ticket:
        """Assigns ticket to a support engineer and transitions status to Assigned."""
        # Retrieve engineer user
        query = select(User).where(User.id == engineer_id).options(selectinload(User.role))
        res = await db.execute(query)
        engineer = res.scalars().first()
        if not engineer or engineer.role.name != "Support Engineer":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="User is not a valid Support Engineer"
            )
            
        ticket_update = TicketUpdate(
            assigned_engineer_id=engineer_id,
            status="Assigned"
        )
        return await TicketService.update_ticket(db, ticket_id, ticket_update, current_user)

    @staticmethod
    async def add_comment(
        db: AsyncSession,
        ticket_id: int,
        comment_in: TicketCommentCreate,
        author: User
    ) -> TicketComment:
        """Adds a comment to a ticket, sending appropriate notification."""
        ticket = await TicketService.get_ticket(db, ticket_id, author)
        
        db_comment = TicketComment(
            ticket_id=ticket.id,
            author_id=author.id,
            content=comment_in.content
        )
        db.add(db_comment)
        await db.commit()
        await db.refresh(db_comment)
        
        # Log activity
        await log_service.log_activity(
            db,
            author.id,
            f"Added comment on ticket: '{ticket.title}'",
            ticket.id
        )
        
        # Notifications
        # If author is creator, notify the assigned engineer (if any)
        if author.id == ticket.creator_id and ticket.assigned_engineer_id:
            await log_service.create_notification(
                db,
                ticket.assigned_engineer_id,
                f"New comment from employee on ticket '{ticket.title}'",
                ticket.id
            )
        # If author is the engineer, notify the creator
        elif ticket.assigned_engineer_id and author.id == ticket.assigned_engineer_id:
            await log_service.create_notification(
                db,
                ticket.creator_id,
                f"New comment from engineer on ticket '{ticket.title}'",
                ticket.id
            )
            
        return db_comment

    @staticmethod
    async def add_attachment(
        db: AsyncSession,
        ticket_id: int,
        file_name: str,
        file_path: str,
        content_type: str,
        uploaded_by: User
    ) -> TicketAttachment:
        """Attaches a file to a ticket."""
        ticket = await TicketService.get_ticket(db, ticket_id, uploaded_by)
        
        db_attachment = TicketAttachment(
            ticket_id=ticket.id,
            uploaded_by_id=uploaded_by.id,
            file_name=file_name,
            file_path=file_path,
            content_type=content_type
        )
        db.add(db_attachment)
        await db.commit()
        await db.refresh(db_attachment)
        
        await log_service.log_activity(
            db,
            uploaded_by.id,
            f"Uploaded attachment '{file_name}' to ticket",
            ticket.id
        )
        return db_attachment
