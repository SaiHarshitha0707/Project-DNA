from datetime import datetime
from pydantic import BaseModel


class NotificationOut(BaseModel):
    id: int
    title: str
    detail: str
    time: str
    unread: bool
    created_at: datetime
