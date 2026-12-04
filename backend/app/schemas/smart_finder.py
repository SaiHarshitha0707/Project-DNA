from pydantic import BaseModel


class SmartFinderResponse(BaseModel):
    ai_available: bool = False
    source: str  # "database" | "unavailable"
    name: str
    category: str
    description: str
    applications: list[str]
    project_ideas: list[str]
    image_url: str | None = None
    notes: str | None = None
    matched_component_id: int | None = None
