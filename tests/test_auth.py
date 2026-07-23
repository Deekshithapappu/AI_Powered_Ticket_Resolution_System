import pytest
from httpx import AsyncClient

@pytest.mark.asyncio
async def test_register_user(client: AsyncClient, db):
    """Tests registering a new user."""
    payload = {
        "email": "testuser@example.com",
        "name": "Test User",
        "password": "Password123!"
    }
    response = await client.post("/api/v1/auth/register", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert data["email"] == "testuser@example.com"
    assert data["name"] == "Test User"
    assert "id" in data
    assert data["role"]["name"] == "Employee"  # Default role

@pytest.mark.asyncio
async def test_register_duplicate_email(client: AsyncClient, db):
    """Tests that registering with an existing email fails."""
    payload = {
        "email": "duplicate@example.com",
        "name": "Dup User",
        "password": "Password123!"
    }
    # First registration
    await client.post("/api/v1/auth/register", json=payload)
    
    # Second registration
    response = await client.post("/api/v1/auth/register", json=payload)
    assert response.status_code == 400
    assert response.json()["detail"] == "Email already registered"

@pytest.mark.asyncio
async def test_login_success(client: AsyncClient, db):
    """Tests successful login with seeded admin account."""
    # Seeded admin is admin@ticketsystem.com / AdminPass123!
    login_data = {
        "username": "admin@ticketsystem.com",
        "password": "AdminPass123!"
    }
    response = await client.post("/api/v1/auth/login", data=login_data)
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"

@pytest.mark.asyncio
async def test_login_invalid_credentials(client: AsyncClient, db):
    """Tests login fails with invalid credentials."""
    login_data = {
        "username": "admin@ticketsystem.com",
        "password": "WrongPassword!"
    }
    response = await client.post("/api/v1/auth/login", data=login_data)
    assert response.status_code == 400
    assert response.json()["detail"] == "Incorrect email or password"

@pytest.mark.asyncio
async def test_get_me(client: AsyncClient, db):
    """Tests fetching the current user profile using JWT token."""
    # Log in to get token
    login_data = {
        "username": "admin@ticketsystem.com",
        "password": "AdminPass123!"
    }
    login_response = await client.post("/api/v1/auth/login", data=login_data)
    token = login_response.json()["access_token"]
    
    # Call me endpoint
    headers = {"Authorization": f"Bearer {token}"}
    response = await client.get("/api/v1/auth/me", headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert data["email"] == "admin@ticketsystem.com"
    assert data["role"]["name"] == "Administrator"
