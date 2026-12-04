from datetime import date
from pydantic import BaseModel, Field


class BorrowRequestCreate(BaseModel):
    component_id: int
    quantity: int = Field(default=1, ge=1, le=50)
    project: str = Field(default="Student project", min_length=1, max_length=160)
    purpose: str = Field(default="Project development", min_length=1, max_length=255)
    due_date: date | None = None


class BorrowRequestOut(BaseModel):
    id: int
    student_id: int
    student_name: str
    student_code: str
    component_id: int
    component_name: str
    component_image: str
    quantity: int
    project: str
    purpose: str
    request_status: str
    requested_at: str
    due_date: str
    approved_at: str | None = None
    returned_at: str | None = None


class UsageHistoryOut(BaseModel):
    id: int
    borrow_request_id: int
    student_id: int
    student_name: str
    component_id: int
    component_name: str
    component_image: str
    project: str
    borrowed_at: str
    returned_at: str | None
    status: str  # "Borrowed" | "Returned"


class AdminDashboardOut(BaseModel):
    component_types: int
    total_units: int
    available_units: int
    total_requests: int
    pending_requests: int
    approved_requests: int
    issued_requests: int
    returned_requests: int
    active_projects: int
