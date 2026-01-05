
# backend/schemas.py

from typing import List, Optional
from pydantic import BaseModel

class RetrievalRequest(BaseModel):
    query: str

class FAQMatch(BaseModel):
    score: float
    question: str
    answer: str
    timestamp: Optional[str] = None

class LatestMessageBlock(BaseModel):
    score: float
    summary: str
    recent_messages: List[str] = []
    timestamp: Optional[str] = None

class EntitiesRelationsBlock(BaseModel):
    score: float
    entities: List[str] = []
    relations: List[str] = []
    timestamp: Optional[str] = None

class RetrievalResponse(BaseModel):
    query: str
    faq_matches: List[FAQMatch] = []
    latest_messages: List[LatestMessageBlock] = []
    entities_relations: List[EntitiesRelationsBlock] = []
