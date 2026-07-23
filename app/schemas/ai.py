from pydantic import BaseModel
from typing import List, Optional

class PredictPriorityRequest(BaseModel):
    title: str
    description: str

class PredictPriorityResponse(BaseModel):
    priority: str

class SimilarTicketRequest(BaseModel):
    title: str
    description: str

class SimilarTicketResponse(BaseModel):
    ticket_id: Optional[int] = None
    title: str
    description: str
    resolution: str
    similarity_score: Optional[float] = None
