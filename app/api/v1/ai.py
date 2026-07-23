from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List

from app.database.session import get_db
from app.schemas.ai import (
    PredictPriorityRequest, PredictPriorityResponse,
    SimilarTicketRequest, SimilarTicketResponse
)
from app.ai.model import predict_priority
from app.ai.similarity import get_similar_tickets
from app.api.deps import get_current_user
from app.models.user import User

router = APIRouter()

# Authenticated users only
auth_required = get_current_user

@router.post("/predict-priority", response_model=PredictPriorityResponse)
async def predict_ticket_priority(
    payload: PredictPriorityRequest,
    current_user: User = Depends(auth_required)
):
    """Predicts a ticket's priority (Low, Medium, High, Critical) from its title and description."""
    predicted = predict_priority(payload.title, payload.description)
    return {"priority": predicted}


@router.post("/similar-ticket", response_model=List[SimilarTicketResponse])
async def find_similar_resolved_tickets(
    payload: SimilarTicketRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(auth_required)
):
    """Recommends resolved tickets from the knowledge base that are textually similar to the input description."""
    results = await get_similar_tickets(db, payload.title, payload.description, limit=3)
    return results
