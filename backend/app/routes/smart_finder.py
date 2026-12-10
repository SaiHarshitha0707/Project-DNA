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
    Runs YOLO26n detection on uploaded images, enriches with Qwen3 RAG (if active),
    and verifies lab stock from MySQL.
    """
    has_image = bool(image and image.filename)
    image_bytes = await image.read() if has_image else None
    image_type = image.content_type if has_image else None
    return lookup_component_in_database(
        db,
        component_name=component_name,
        has_image=has_image,
        image_bytes=image_bytes,
        image_type=image_type,
    )
