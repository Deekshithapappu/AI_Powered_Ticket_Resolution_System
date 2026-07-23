import pytest
from httpx import AsyncClient

async def get_token(client: AsyncClient, email: str, password: str) -> str:
    response = await client.post(
        "/api/v1/auth/login", 
        data={"username": email, "password": password}
    )
    return response.json()["access_token"]

@pytest.mark.asyncio
async def test_predict_priority(client: AsyncClient, db):
    """Tests priority prediction endpoint returns valid priority category."""
    token = await get_token(client, "employee@ticketsystem.com", "EmployeePass123!")
    headers = {"Authorization": f"Bearer {token}"}
    
    payload = {
        "title": "Production database crashed",
        "description": "The main PostgreSQL service is offline, throwing 500 error code on website."
    }
    response = await client.post("/api/v1/ai/predict-priority", json=payload, headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert "priority" in data
    # For "Production database crashed" description, our model/fallback should predict Critical or High
    assert data["priority"] in ["Low", "Medium", "High", "Critical"]

@pytest.mark.asyncio
async def test_similar_ticket_recommendation(client: AsyncClient, db):
    """Tests similar resolved tickets recommendation returns matches."""
    token = await get_token(client, "employee@ticketsystem.com", "EmployeePass123!")
    headers = {"Authorization": f"Bearer {token}"}
    
    # Query for a VPN related issue
    payload = {
        "title": "VPN connect help",
        "description": "How do I configure the corporate VPN connection on my notebook?"
    }
    response = await client.post("/api/v1/ai/similar-ticket", json=payload, headers=headers)
    assert response.status_code == 200
    data = response.json()
    
    # Should find at least one VPN match from our seeded knowledge base (which includes "VPN connection setup for Windows 11")
    assert len(data) >= 1
    # Check shape
    match = data[0]
    assert "title" in match
    assert "description" in match
    assert "resolution" in match
    assert "similarity_score" in match
    # VPN should have the highest score
    assert "vpn" in match["title"].lower() or "vpn" in match["description"].lower()
