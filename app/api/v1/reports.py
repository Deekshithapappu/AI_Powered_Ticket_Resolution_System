from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload
from sqlalchemy import func
import csv
import io
from typing import Dict, Any, List

from app.database.session import get_db
from app.models.ticket import Ticket
from app.models.user import User, Role
from app.api.deps import get_current_user, RoleChecker

router = APIRouter()

admin_or_engineer = RoleChecker(["Administrator", "Support Engineer"])
auth_required = get_current_user

@router.get("/dashboard")
async def get_dashboard_stats(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(auth_required)
):
    """Retrieves tickets counts broken down by status, priority, department, and active workload."""
    # Build filter depending on role
    # Employees only see statistics about their own tickets
    is_employee = current_user.role.name == "Employee"
    
    # 1. Counts by Status
    status_query = select(Ticket.status, func.count(Ticket.id))
    if is_employee:
        status_query = status_query.where(Ticket.creator_id == current_user.id)
    status_query = status_query.group_by(Ticket.status)
    status_result = await db.execute(status_query)
    status_counts = {status: count for status, count in status_result.all()}
    
    # 2. Counts by Priority
    priority_query = select(Ticket.priority, func.count(Ticket.id))
    if is_employee:
        priority_query = priority_query.where(Ticket.creator_id == current_user.id)
    priority_query = priority_query.group_by(Ticket.priority)
    priority_result = await db.execute(priority_query)
    priority_counts = {priority: count for priority, count in priority_result.all()}
    
    # 3. Workload per Engineer (Only visible to Admin/Engineers)
    workloads = []
    if not is_employee:
        # Find all support engineers
        eng_role_query = select(Role).where(Role.name == "Support Engineer")
        res_role = await db.execute(eng_role_query)
        eng_role = res_role.scalars().first()
        
        if eng_role:
            eng_query = (
                select(User)
                .where(User.role_id == eng_role.id)
                .options(selectinload(User.department))
            )
            res_eng = await db.execute(eng_query)
            engineers = res_eng.scalars().all()
            
            # Count active tickets (not Resolved or Closed) per engineer
            active_ticket_query = (
                select(Ticket.assigned_engineer_id, func.count(Ticket.id))
                .where(Ticket.status.notin_(["Resolved", "Closed"]))
                .group_by(Ticket.assigned_engineer_id)
            )
            res_active = await db.execute(active_ticket_query)
            active_counts = {eng_id: count for eng_id, count in res_active.all() if eng_id is not None}
            
            for eng in engineers:
                workloads.append({
                    "engineer_id": eng.id,
                    "name": eng.name,
                    "email": eng.email,
                    "department": eng.department.name if eng.department else "None",
                    "active_tickets_count": active_counts.get(eng.id, 0)
                })

    # Total ticket count
    total_query = select(func.count(Ticket.id))
    if is_employee:
        total_query = total_query.where(Ticket.creator_id == current_user.id)
    total_res = await db.execute(total_query)
    total_tickets = total_res.scalar() or 0

    return {
        "total_tickets": total_tickets,
        "status_breakdown": status_counts,
        "priority_breakdown": priority_counts,
        "engineer_workloads": workloads
    }


@router.get("/reports")
async def export_tickets_report(
    db: AsyncSession = Depends(get_db),
    admin_or_eng: User = Depends(admin_or_engineer)
):
    """Exports all tickets as a downloadable CSV spreadsheet. Restricted to Admins & Engineers."""
    # Query all tickets
    query = (
        select(Ticket)
        .options(
            selectinload(Ticket.creator),
            selectinload(Ticket.assigned_engineer),
            selectinload(Ticket.department)
        )
        .order_by(Ticket.created_at.desc())
    )
    result = await db.execute(query)
    tickets = result.scalars().all()
    
    # Generate CSV in memory
    output = io.StringIO()
    writer = csv.writer(output)
    
    # Header row
    writer.writerow([
        "Ticket ID", "Title", "Description", "Priority", "Status", 
        "Priority Predicted by AI", "Creator Name", "Creator Email", 
        "Assigned Engineer", "Department", "Created At", "Updated At"
    ])
    
    for t in tickets:
        writer.writerow([
            t.id,
            t.title,
            t.description,
            t.priority,
            t.status,
            "Yes" if t.priority_is_ai else "No",
            t.creator.name,
            t.creator.email,
            t.assigned_engineer.name if t.assigned_engineer else "Unassigned",
            t.department.name,
            t.created_at.strftime("%Y-%m-%d %H:%M:%S"),
            t.updated_at.strftime("%Y-%m-%d %H:%M:%S")
        ])
        
    output.seek(0)
    
    # Stream the file
    response = StreamingResponse(
        iter([output.getvalue()]), 
        media_type="text/csv"
    )
    response.headers["Content-Disposition"] = "attachment; filename=ticket_resolution_report.csv"
    return response
