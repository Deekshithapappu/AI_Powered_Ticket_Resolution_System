from app.database.base import Base
from app.models.user import User, Role, Department
from app.models.ticket import Ticket, TicketComment, TicketAttachment
from app.models.log import ActivityLog, Notification
from app.models.knowledge import ResolvedKnowledgeBase

__all__ = [
    "Base",
    "User",
    "Role",
    "Department",
    "Ticket",
    "TicketComment",
    "TicketAttachment",
    "ActivityLog",
    "Notification",
    "ResolvedKnowledgeBase",
]
