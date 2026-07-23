from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload
from typing import List

from app.database.session import get_db
from app.models.log import ActivityLog, Notification
from app.models.user import User
from app.api.deps import get_current_user, RoleChecker

router = APIRouter()

admin_only = RoleChecker(["Administrator"])
auth_required = get_current_user

@router.get("/notifications")
async def list_notifications(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(auth_required)
):
    """Retrieves all notifications for the authenticated user, ordered by creation time."""
    query = (
        select(Notification)
        .where(Notification.user_id == current_user.id)
        .order_by(Notification.created_at.desc())
    )
    result = await db.execute(query)
    notifications = result.scalars().all()
    
    # Format response simply
    return [
        {
            "id": n.id,
            "message": n.message,
            "is_read": n.is_read,
            "ticket_id": n.ticket_id,
            "created_at": n.created_at
        }
        for n in notifications
    ]


@router.put("/notifications/{notification_id}/read")
async def mark_notification_read(
    notification_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(auth_required)
):
    """Marks a specific notification as read."""
    query = select(Notification).where(
        Notification.id == notification_id,
        Notification.user_id == current_user.id
    )
    res = await db.execute(query)
    notification = res.scalars().first()
    if not notification:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found"
        )
        
    notification.is_read = True
    await db.commit()
    return {"status": "success", "message": "Notification marked as read"}


@router.get("/logs")
async def view_activity_logs(
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(admin_only)
):
    """Admin-only: list all system-wide activity logs for auditing."""
    query = (
        select(ActivityLog)
        .options(selectinload(ActivityLog.user))
        .order_by(ActivityLog.created_at.desc())
        .limit(200)
    )
    result = await db.execute(query)
    logs = result.scalars().all()
    
    return [
        {
            "id": log.id,
            "user_email": log.user.email if log.user else "System",
            "action": log.action,
            "ticket_id": log.ticket_id,
            "created_at": log.created_at
        }
        for log in logs
    ]
