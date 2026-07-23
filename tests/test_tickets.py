import pytest
from httpx import AsyncClient
import io

async def get_token(client: AsyncClient, email: str, password: str) -> str:
    """Helper to fetch access token for a user."""
    response = await client.post(
        "/api/v1/auth/login", 
        data={"username": email, "password": password}
    )
    return response.json()["access_token"]

@pytest.mark.asyncio
async def test_ticket_lifecycle(client: AsyncClient, db):
    """Integratively tests ticket creation, listing, assignment, status update, and commenting."""
    # Obtain auth headers
    emp_token = await get_token(client, "employee@ticketsystem.com", "EmployeePass123!")
    eng_token = await get_token(client, "engineer@ticketsystem.com", "EngineerPass123!")
    admin_token = await get_token(client, "admin@ticketsystem.com", "AdminPass123!")
    
    emp_headers = {"Authorization": f"Bearer {emp_token}"}
    eng_headers = {"Authorization": f"Bearer {eng_token}"}
    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    
    # Get IT department and Employee info
    me_response = await client.get("/api/v1/auth/me", headers=emp_headers)
    emp_id = me_response.json()["id"]
    dept_id = me_response.json()["department"]["id"]
    
    # 1. Create Ticket (as Employee)
    ticket_payload = {
        "title": "VPN login failing on Windows 11",
        "description": "Getting authentication error whenever I try to connect to vpn.corporate.com",
        "department_id": dept_id
    }
    create_response = await client.post("/api/v1/tickets/", json=ticket_payload, headers=emp_headers)
    assert create_response.status_code == 201
    ticket = create_response.json()
    ticket_id = ticket["id"]
    assert ticket["title"] == "VPN login failing on Windows 11"
    assert ticket["status"] == "Open"
    assert ticket["creator_id"] == emp_id
    # Priority should be auto-predicted/assigned (either Medium or High depending on rule)
    assert "priority" in ticket
    
    # 2. Get Ticket (as Employee - Owner)
    get_res = await client.get(f"/api/v1/tickets/{ticket_id}", headers=emp_headers)
    assert get_res.status_code == 200
    assert get_res.json()["id"] == ticket_id
    
    # 3. Try to get ticket as another Employee (Unauthorized)
    # Register another employee first
    other_payload = {
        "email": "other_emp@example.com",
        "name": "Other Emp",
        "password": "Password123!"
    }
    await client.post("/api/v1/auth/register", json=other_payload)
    other_token = await get_token(client, "other_emp@example.com", "Password123!")
    other_headers = {"Authorization": f"Bearer {other_token}"}
    
    unauth_get = await client.get(f"/api/v1/tickets/{ticket_id}", headers=other_headers)
    assert unauth_get.status_code == 403
    
    # 4. List tickets (Employee only sees their own)
    list_emp = await client.get("/api/v1/tickets/", headers=emp_headers)
    assert list_emp.status_code == 200
    assert len(list_emp.json()) >= 1
    
    list_other = await client.get("/api/v1/tickets/", headers=other_headers)
    assert len(list_other.json()) == 0
    
    # Admin lists all tickets
    list_admin = await client.get("/api/v1/tickets/", headers=admin_headers)
    assert len(list_admin.json()) >= 1
    
    # 5. Assign Ticket to Engineer (as Admin)
    # Get engineer user ID
    eng_me = await client.get("/api/v1/auth/me", headers=eng_headers)
    engineer_id = eng_me.json()["id"]
    
    assign_res = await client.post(
        f"/api/v1/tickets/{ticket_id}/assign?engineer_id={engineer_id}", 
        headers=admin_headers
    )
    assert assign_res.status_code == 200
    assert assign_res.json()["status"] == "Assigned"
    assert assign_res.json()["assigned_engineer_id"] == engineer_id
    
    # 6. Add Comment (as Engineer)
    comment_payload = {"content": "Checking active directory logs for your connection attempts."}
    comment_res = await client.post(
        f"/api/v1/tickets/{ticket_id}/comments", 
        json=comment_payload, 
        headers=eng_headers
    )
    assert comment_res.status_code == 201
    assert comment_res.json()["content"] == comment_payload["content"]
    assert comment_res.json()["author_id"] == engineer_id
    
    # 7. Update status to Resolved (as Engineer)
    resolve_res = await client.put(
        f"/api/v1/tickets/{ticket_id}/status?status_name=Resolved&resolution=Updated+account+MFA+configuration",
        headers=eng_headers
    )
    assert resolve_res.status_code == 200
    assert resolve_res.json()["status"] == "Resolved"
    
    # Verify comment and relationships are loaded on get ticket
    ticket_details = await client.get(f"/api/v1/tickets/{ticket_id}", headers=emp_headers)
    assert len(ticket_details.json()["comments"]) == 1
    assert ticket_details.json()["comments"][0]["content"] == comment_payload["content"]

@pytest.mark.asyncio
async def test_upload_attachment(client: AsyncClient, db):
    """Tests file upload functionality against tickets."""
    emp_token = await get_token(client, "employee@ticketsystem.com", "EmployeePass123!")
    emp_headers = {"Authorization": f"Bearer {emp_token}"}
    
    # Get a department
    me_response = await client.get("/api/v1/auth/me", headers=emp_headers)
    dept_id = me_response.json()["department"]["id"]
    
    # Create ticket
    ticket_payload = {
        "title": "Broken monitor screen",
        "description": "Screen cracked during shipping.",
        "department_id": dept_id
    }
    create_res = await client.post("/api/v1/tickets/", json=ticket_payload, headers=emp_headers)
    ticket_id = create_res.json()["id"]
    
    # Upload dummy file
    file_content = b"fake screenshot binary data"
    file_data = {"file": ("screenshot.png", io.BytesIO(file_content), "image/png")}
    
    upload_res = await client.post(
        f"/api/v1/tickets/{ticket_id}/attachments", 
        files=file_data, 
        headers=emp_headers
    )
    assert upload_res.status_code == 201
    data = upload_res.json()
    assert data["file_name"] == "screenshot.png"
    assert data["content_type"] == "image/png"
    assert "static/uploads/" in data["file_path"]
