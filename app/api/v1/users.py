from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload
from typing import List

from app.database.session import get_db
from app.models.user import User, Role, Department
from app.schemas.user import UserResponse, UserUpdate, DepartmentResponse, DepartmentCreate, RoleResponse
from app.api.deps import get_current_user, RoleChecker
from app.core.security import get_password_hash

router = APIRouter()

# Instantiate RBAC checkers
admin_only = RoleChecker(["Administrator"])
auth_required = get_current_user

@router.get("/users", response_model=List[UserResponse])
async def list_users(
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(admin_only)
):
    """Admin-only: list all users in the system."""
    query = (
        select(User)
        .options(selectinload(User.role), selectinload(User.department))
        .order_by(User.id)
    )
    result = await db.execute(query)
    return result.scalars().all()


@router.put("/users/{user_id}", response_model=UserResponse)
async def update_user(
    user_id: int,
    user_in: UserUpdate,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(admin_only)
):
    """Admin-only: update user details, role, department, or active status."""
    # Find existing user
    query = (
        select(User)
        .where(User.id == user_id)
        .options(selectinload(User.role), selectinload(User.department))
    )
    result = await db.execute(query)
    db_user = result.scalars().first()
    if not db_user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
        
    # Apply updates
    if user_in.email is not None:
        # Check if email taken by someone else
        check_query = select(User).where(User.email == user_in.email, User.id != user_id)
        check_res = await db.execute(check_query)
        if check_res.scalars().first():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email already in use"
            )
        db_user.email = user_in.email
        
    if user_in.name is not None:
        db_user.name = user_in.name
        
    if user_in.password is not None:
        db_user.hashed_password = get_password_hash(user_in.password)
        
    if user_in.is_active is not None:
        db_user.is_active = user_in.is_active
        
    if user_in.role_id is not None:
        role_query = select(Role).where(Role.id == user_in.role_id)
        role_res = await db.execute(role_query)
        if not role_res.scalars().first():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Role not found"
            )
        db_user.role_id = user_in.role_id
        
    if user_in.department_id is not None:
        dept_query = select(Department).where(Department.id == user_in.department_id)
        dept_res = await db.execute(dept_query)
        if not dept_res.scalars().first():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Department not found"
            )
        db_user.department_id = user_in.department_id

    await db.commit()
    
    # Reload user
    reload_query = (
        select(User)
        .where(User.id == user_id)
        .options(selectinload(User.role), selectinload(User.department))
    )
    reload_res = await db.execute(reload_query)
    return reload_res.scalars().first()


@router.get("/departments", response_model=List[DepartmentResponse])
async def list_departments(
    db: AsyncSession = Depends(get_db)
):
    """View all available departments (public for registration and ticket forms)."""
    query = select(Department).order_by(Department.name)
    result = await db.execute(query)
    return result.scalars().all()


@router.post("/departments", response_model=DepartmentResponse, status_code=status.HTTP_201_CREATED)
async def create_department(
    dept_in: DepartmentCreate,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(admin_only)
):
    """Admin-only: create a new department."""
    # Check if exists
    query = select(Department).where(Department.name == dept_in.name)
    res = await db.execute(query)
    if res.scalars().first():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Department already exists"
        )
        
    db_dept = Department(name=dept_in.name)
    db.add(db_dept)
    await db.commit()
    await db.refresh(db_dept)
    return db_dept


@router.get("/roles", response_model=List[RoleResponse])
async def list_roles(
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(admin_only)
):
    """Admin-only: list all roles."""
    query = select(Role).order_by(Role.id)
    result = await db.execute(query)
    return result.scalars().all()
