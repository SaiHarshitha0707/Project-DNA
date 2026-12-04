from fastapi import APIRouter, Depends, File, Form, UploadFile
from sqlalchemy.orm import Session

from ..database import get_db
from ..schemas.smart_finder import SmartFinderResponse
from ..services.smart_finder_service import lookup_component_in_database

router = APIRouter(prefix="/api/smart-finder", tags=["Smart Component Finder"])


@router.post("/analyze", response_model=SmartFinderResponse)
async def analyze_component(
    component_name: str = Form(default=""),
    image: UploadFile | None = File(default=None),
    db: Session = Depends(get_db),
):
    """
    Smart Component Finder endpoint matching the frontend's FormData contract.
    AI models are currently unavailable; searches the MySQL catalog for text queries
    and gracefully reports unavailability for image recognition.
    """
    has_image = bool(image and image.filename)
    return lookup_component_in_database(db, component_name=component_name, has_image=has_image)
