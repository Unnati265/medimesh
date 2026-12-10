from dataclasses import dataclass
from typing import List


@dataclass
class AIExplanation:
    summary: str
    why: List[str]
    affected_facilities: List[str]
    recommended_actions: List[str]
    caveats: List[str]
    cited_fact_ids: List[str]
    mode: str  # "llm" | "template"
    validation_passed: bool
