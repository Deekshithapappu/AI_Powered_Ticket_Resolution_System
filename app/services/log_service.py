from sqlalchemy.ext.asyncio import AsyncSession
from app.models.log import ActivityLog, Notification

class LogService:
    @staticmethod
    async def log_activity(
        db: AsyncSession, 
        user_id: int | None, 
        action: str, 
        ticket_id: int | None = None
    ) -> ActivityLog:
        """Creates an audit log entry for a user action."""
        db_log = ActivityLog(
            user_id=user_id,
            action=action,
            ticket_id=ticket_id
        )
        db.add(db_log)
        await db.commit()
        return db_log

    @staticmethod
    async def create_notification(
        db: AsyncSession, 
        user_id: int, 
        message: str, 
        ticket_id: int | None = None
    ) -> Notification:
        """Creates a push notification entry in the database for a user."""
        db_notification = Notification(
            user_id=user_id,
            message=message,
            ticket_id=ticket_id,
            is_read=False
        )
        db.add(db_notification)
        await db.commit()
        return db_notification

log_service = LogService()
