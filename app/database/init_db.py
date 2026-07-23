from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from app.models.user import Role, Department, User
from app.core.security import get_password_hash

async def init_db(db: AsyncSession) -> None:
    """Seeds the database with essential roles, departments, and a default admin user."""
    # Seed Roles
    roles = ["Employee", "Support Engineer", "Administrator"]
    for role_name in roles:
        query = select(Role).where(Role.name == role_name)
        result = await db.execute(query)
        db_role = result.scalars().first()
        if not db_role:
            db_role = Role(name=role_name)
            db.add(db_role)
            
    # Seed Departments
    departments = ["IT", "HR", "Finance", "Operations"]
    for dept_name in departments:
        query = select(Department).where(Department.name == dept_name)
        result = await db.execute(query)
        db_dept = result.scalars().first()
        if not db_dept:
            db_dept = Department(name=dept_name)
            db.add(db_dept)
            
    await db.commit()
    
    # Create default Admin if not exists
    query = select(User).where(User.email == "admin@ticketsystem.com")
    result = await db.execute(query)
    admin_user = result.scalars().first()
    if not admin_user:
        # Fetch Admin role
        query_role = select(Role).where(Role.name == "Administrator")
        res_role = await db.execute(query_role)
        admin_role = res_role.scalars().first()
        
        # Fetch IT department
        query_dept = select(Department).where(Department.name == "IT")
        res_dept = await db.execute(query_dept)
        it_dept = res_dept.scalars().first()
        
        admin_user = User(
            name="System Admin",
            email="admin@ticketsystem.com",
            hashed_password=get_password_hash("AdminPass123!"),
            role_id=admin_role.id,
            department_id=it_dept.id if it_dept else None,
            is_active=True
        )
        db.add(admin_user)
        await db.commit()

    # Create default Engineer if not exists
    query = select(User).where(User.email == "engineer@ticketsystem.com")
    result = await db.execute(query)
    eng_user = result.scalars().first()
    if not eng_user:
        query_role = select(Role).where(Role.name == "Support Engineer")
        res_role = await db.execute(query_role)
        eng_role = res_role.scalars().first()

        query_dept = select(Department).where(Department.name == "IT")
        res_dept = await db.execute(query_dept)
        it_dept = res_dept.scalars().first()

        eng_user = User(
            name="Alice Support",
            email="engineer@ticketsystem.com",
            hashed_password=get_password_hash("EngineerPass123!"),
            role_id=eng_role.id,
            department_id=it_dept.id if it_dept else None,
            is_active=True
        )
        db.add(eng_user)
        await db.commit()

    # Create default Employee if not exists
    query = select(User).where(User.email == "employee@ticketsystem.com")
    result = await db.execute(query)
    emp_user = result.scalars().first()
    if not emp_user:
        query_role = select(Role).where(Role.name == "Employee")
        res_role = await db.execute(query_role)
        emp_role = res_role.scalars().first()

        query_dept = select(Department).where(Department.name == "HR")
        res_dept = await db.execute(query_dept)
        hr_dept = res_dept.scalars().first()

        emp_user = User(
            name="John Doe",
            email="employee@ticketsystem.com",
            hashed_password=get_password_hash("EmployeePass123!"),
            role_id=emp_role.id,
            department_id=hr_dept.id if hr_dept else None,
            is_active=True
        )
        db.add(emp_user)
        await db.commit()

    # Seed Knowledge Base Records
    from app.models.knowledge import ResolvedKnowledgeBase
    kb_query = select(ResolvedKnowledgeBase)
    kb_res = await db.execute(kb_query)
    if not kb_res.scalars().first():
        samples = [
            ResolvedKnowledgeBase(
                ticket_id=None,
                title="VPN connection setup for Windows 11",
                description="Need steps to configure corporate Cisco VPN connection on Windows 11 machine.",
                resolution="Download Cisco AnyConnect client from Portal, install, set target address to vpn.corporate.com, and authenticate with Azure AD MFA."
            ),
            ResolvedKnowledgeBase(
                ticket_id=None,
                title="Printer offline on 3rd floor",
                description="The Xerox printer on the 3rd floor is showing offline and not printing.",
                resolution="Restarted the print spooler server on printer-301 and cleared the blocked print queue jobs. Printer is now online."
            ),
            ResolvedKnowledgeBase(
                ticket_id=None,
                title="Outlook email login error 0x8004010F",
                description="Getting synchronization error 0x8004010F when starting Microsoft Outlook.",
                resolution="Recreated the Outlook profile in Mail settings in Windows Control Panel. Set the new profile as default."
            ),
            ResolvedKnowledgeBase(
                ticket_id=None,
                title="Reset MFA for lost phone",
                description="I lost my phone and cannot log in using Microsoft Authenticator MFA.",
                resolution="Admin cleared the existing MFA devices list in Azure Active Directory, generating a new registration QR code for the user."
            )
        ]
        db.add_all(samples)
        await db.commit()

