import io
import logging
from PIL import Image, UnidentifiedImageError
import httpx
from fastapi import HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload

from ..config import BASE_DIR, settings
from ..models import Category, Component
from ..schemas.smart_finder import SmartFinderResponse

logger = logging.getLogger(__name__)

YOLO_MODEL_PATH = BASE_DIR / "models" / "best.pt"
_yolo_model = None


def _get_yolo_model():
    """Lazy-load and cache the trained YOLO26n model."""
    global _yolo_model
    if _yolo_model is None:
        if not YOLO_MODEL_PATH.exists():
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="YOLO model checkpoint (models/best.pt) is missing on the server.",
            )
        from ultralytics import YOLO

        _yolo_model = YOLO(str(YOLO_MODEL_PATH))
        logger.info("Loaded YOLO26n checkpoint from %s", YOLO_MODEL_PATH)
    return _yolo_model


def identify_with_yolo(
    image_bytes: bytes,
    image_type: str,
    conf_threshold: float = 0.25,
) -> list[tuple[str, str, float]]:
    """
    Run YOLO26n inference on uploaded image bytes.
    Returns list of (display_name, raw_class_name, confidence) sorted by confidence desc.
    """
    allowed_types = {"", "image/jpeg", "image/jpg", "image/png", "image/webp"}
    if image_type and image_type.lower() not in allowed_types:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please upload a JPG, PNG, or WEBP image.",
        )

    try:
        pil_img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    except (UnidentifiedImageError, OSError):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or corrupted image file.",
        )

    model = _get_yolo_model()
    results = model.predict(
        source=pil_img,
        conf=conf_threshold,
        iou=0.5,
        agnostic_nms=True,
        verbose=False,
    )

    detections: list[tuple[str, str, float]] = []
    if results and results[0].boxes is not None:
        for box in results[0].boxes:
            cls_id = int(box.cls[0])
            conf = float(box.conf[0])
            raw_name = str(model.names[cls_id])
            display_name = raw_name.replace("-", " ")
            detections.append((display_name, raw_name, conf))

    detections.sort(key=lambda item: item[2], reverse=True)
    return detections


def ask_colab_rag(query: str) -> str:
    if not settings.colab_rag_url or not settings.colab_rag_api_key:
        raise HTTPException(
            status_code=503,
            detail="Colab RAG service is not configured.",
        )

    try:
        response = httpx.post(
            f"{settings.colab_rag_url.rstrip('/')}/explain",
            headers={"X-API-Key": settings.colab_rag_api_key},
            json={"query": query},
            timeout=120,
        )
        response.raise_for_status()
        answer = response.json().get("answer", "")
        if not answer:
            raise HTTPException(
                status_code=503,
                detail="Qwen3 returned an empty answer.",
            )
        return answer
    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail="Qwen3 took too long to respond.")
    except httpx.HTTPStatusError as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Colab AI service returned error {exc.response.status_code}.",
        )
    except httpx.RequestError:
        raise HTTPException(
            status_code=503,
            detail="Could not connect to the Colab AI service.",
        )


def _try_rag_explanation(query: str) -> str | None:
    """Fetch Qwen3 RAG explanation when configured, falling back gracefully if offline."""
    if not settings.colab_rag_url or not settings.colab_rag_api_key:
        return None
    try:
        return ask_colab_rag(query)
    except HTTPException as exc:
        logger.warning("Colab RAG unavailable (%s); using fallback details.", exc.detail)
        return None


def find_component(db: Session, search_name: str):
    pattern = f"%{search_name}%"
    return db.scalar(
        select(Component)
        .join(Component.category)
        .options(joinedload(Component.category))
        .where(
            or_(
                Component.component_name.ilike(pattern),
                Component.description.ilike(pattern),
                Category.category_name.ilike(pattern),
            )
        )
        .order_by(Component.available_quantity.desc(), Component.id.asc())
    )


def _format_availability(match: Component) -> str:
    if match.available_quantity > 0:
        return f"In stock: {match.available_quantity} of {match.total_quantity} unit(s) at {match.location}."
    return f"Currently out of stock: 0 of {match.total_quantity} available at {match.location}."


def lookup_component_in_database(
    db: Session,
    component_name: str,
    has_image: bool,
    image_bytes: bytes | None = None,
    image_type: str | None = None,
) -> SmartFinderResponse:
    clean_name = component_name.strip()

    if has_image:
        if not image_bytes:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Uploaded image file is empty.",
            )

        detections = identify_with_yolo(image_bytes, image_type or "")

        if not detections:
            if not clean_name:
                return SmartFinderResponse(
                    ai_available=True,
                    source="ai",
                    name="Unable to identify confidently",
                    category="Uncertain",
                    description="No known Project DNA component was detected confidently. Please upload a clearer, closer image or enter a component name.",
                    applications=[],
                    project_ideas=[],
                    notes="YOLO26n found no detections above the 25% confidence threshold.",
                )
        else:
            top_display, top_raw, top_conf = detections[0]
            unique_det_names = list(dict.fromkeys(d[0] for d in detections))
            det_summary = ", ".join(f"{n} ({c:.1%})" for n, _, c in detections[:5])

            rag_answer = _try_rag_explanation(top_display)

            match = (
                find_component(db, top_display)
                or find_component(db, top_raw)
                or (find_component(db, clean_name) if clean_name else None)
            )

            if match:
                cat_name = match.category.category_name if match.category else "Lab Component"
                availability = _format_availability(match)
                desc = (
                    rag_answer
                    or match.description
                    or f"Identified as {top_display} ({top_conf:.1%} confidence)."
                )
                return SmartFinderResponse(
                    ai_available=True,
                    source="ai+database",
                    name=match.component_name,
                    category=cat_name,
                    description=desc,
                    applications=[
                        cat_name,
                        f"Lab storage: {match.location}",
                        f"Condition: {match.condition}",
                    ] + ([f"Also detected: {', '.join(unique_det_names[1:])}"] if len(unique_det_names) > 1 else []),
                    project_ideas=[
                        match.typical_project or "Custom engineering prototype",
                        "Check Explore Components for compatible sensors and controllers",
                    ],
                    image_url=match.image_url or None,
                    notes=f"Detected via YOLO26n: {det_summary}. {availability} Inventory verified from MySQL.",
                    matched_component_id=match.id,
                )

            desc = rag_answer or (
                f"Identified as {top_display} using Project DNA's YOLO26n model "
                f"({top_conf:.1%} confidence)."
            )
            return SmartFinderResponse(
                ai_available=True,
                source="ai",
                name=top_display,
                category="Detected Component",
                description=desc,
                applications=[f"Detected: {n}" for n in unique_det_names],
                project_ideas=[f"Use {top_display} in an electronics, IoT, or hardware prototype"],
                notes=(
                    f"Detected via YOLO26n: {det_summary}. "
                    "Not found in the lab MySQL inventory; stock availability is unknown."
                ),
            )

    if not clean_name:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please enter a component name or upload an image.",
        )

    rag_answer = _try_rag_explanation(clean_name)
    match = find_component(db, clean_name)

    if not match:
        if rag_answer:
            return SmartFinderResponse(
                ai_available=True,
                source="ai",
                name=clean_name,
                category="Engineering Component",
                description=rag_answer,
                applications=[],
                project_ideas=[],
                notes="AI explanation provided. No matching component was found in MySQL inventory.",
            )
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No matching component found for '{clean_name}', and Colab RAG is currently offline.",
        )

    category_name = match.category.category_name if match.category else "Lab Component"
    availability_text = _format_availability(match)

    return SmartFinderResponse(
        ai_available=bool(rag_answer),
        source="ai+database" if rag_answer else "database",
        name=match.component_name,
        category=category_name,
        description=rag_answer or match.description or "Engineering component registered in the Project DNA lab catalog.",
        applications=[
            category_name,
            f"Lab storage: {match.location}",
            f"Condition: {match.condition}",
        ],
        project_ideas=[
            match.typical_project or "Custom engineering prototype",
            "Check Explore Components for compatible sensors and controllers",
        ],
        image_url=match.image_url or None,
        notes=f"{availability_text} Inventory verified from MySQL.",
        matched_component_id=match.id,
    )
