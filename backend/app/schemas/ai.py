from typing import List, Optional
from pydantic import BaseModel, Field

from app.schemas.simulate import ScenarioRequest


class FactItemOut(BaseModel):
    id: str
    category: str
    label: str
    value: str


class AIExplainRequest(BaseModel):
    type: str = Field(..., pattern="^(alert|proposal|expiry|procurement|scenario)$")
    key: Optional[str] = None
    scenario: Optional[ScenarioRequest] = None


class ChatMessageIn(BaseModel):
    role: str = Field(..., pattern="^(user|assistant)$")
    content: str = Field(..., min_length=1, max_length=1000)


class AIChatRequest(BaseModel):
    messages: List[ChatMessageIn] = Field(..., min_length=1, max_length=20)


class AIResponseOut(BaseModel):
    summary: str
    why: List[str]
    affected_facilities: List[str]
    recommended_actions: List[str]
    caveats: List[str]
    cited_fact_ids: List[str]
    mode: str  # llm | template
    validation_passed: bool
    fact_pack: List[FactItemOut]


class AIStatusOut(BaseModel):
    mode: str
    model: str
    llm_configured: bool
