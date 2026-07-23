from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload

from app.core.security import get_password_hash, verify_password, create_access_token
from app.database.session import get_db
from app.models.user import User, Role, Department
from app.schemas.user import UserCreate, UserResponse, Token
from app.api.deps import get_current_user

router = APIRouter()

@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(
    user_in: UserCreate, 
    db: AsyncSession = Depends(get_db)
):
    """Registers a new user. Default role is Employee."""
    # Check if user already exists
    query = select(User).where(User.email == user_in.email)
    result = await db.execute(query)
    if result.scalars().first():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )
        
    # Check role
    role_id = user_in.role_id
    if not role_id:
        # Default to Employee role
        query_role = select(Role).where(Role.name == "Employee")
        res_role = await db.execute(query_role)
        role = res_role.scalars().first()
        if not role:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Default 'Employee' role not configured in database."
            )
        role_id = role.id
    else:
        # Verify provided role exists
        query_role = select(Role).where(Role.id == role_id)
        res_role = await db.execute(query_role)
        if not res_role.scalars().first():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Provided role does not exist"
            )

    # Check department
    if user_in.department_id:
        query_dept = select(Department).where(Department.id == user_in.department_id)
        res_dept = await db.execute(query_dept)
        if not res_dept.scalars().first():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Provided department does not exist"
            )

    # Create new user
    db_user = User(
        name=user_in.name,
        email=user_in.email,
        hashed_password=get_password_hash(user_in.password),
        role_id=role_id,
        department_id=user_in.department_id,
        is_active=True
    )
    db.add(db_user)
    await db.commit()
    
    # Reload user with relationships loaded
    query_reload = (
        select(User)
        .where(User.id == db_user.id)
        .options(selectinload(User.role), selectinload(User.department))
    )
    res_reload = await db.execute(query_reload)
    return res_reload.scalars().first()


@router.post("/login", response_model=Token)
async def login(
    db: AsyncSession = Depends(get_db),
    form_data: OAuth2PasswordRequestForm = Depends()
):
    """Logs in an existing user and returns a JWT access token."""
    # Query user by email (username is matched to email in OAuth2 flow)
    query = (
        select(User)
        .where(User.email == form_data.username)
        .options(selectinload(User.role))
    )
    result = await db.execute(query)
    user = result.scalars().first()
    
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Incorrect email or password"
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User account is deactivated"
        )
        
    # Generate token
    token = create_access_token(subject=user.id)
    return {"access_token": token, "token_type": "bearer"}


@router.get("/me", response_model=UserResponse)
async def get_me(current_user: User = Depends(get_current_user)):
    """Retrieves details of the currently authenticated user."""
    return current_user
