from fastapi import HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload

from ..models import Category, Component
from ..schemas.smart_finder import SmartFinderResponse


def lookup_component_in_database(
    db: Session,
    component_name: str,
    has_image: bool,
) -> SmartFinderResponse:
    """
    Modular Smart Component Finder service.

    AI vision and generative models are currently under development (ai_available=False).
    - If a component name is supplied, query the MySQL catalog for matching parts.
    - If only an image is supplied (or no DB match exists), fail gracefully without
      pretending AI recognition is active.
    """
    clean_name = component_name.strip()

    if not clean_name and has_image:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "AI image recognition is currently unavailable because our dataset and model "
                "are still under development. Please search by component name to look up parts "
                "from the lab database."
            ),
        )

    if not clean_name:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please enter a component name to search the lab database.",
        )

    pattern = f"%{clean_name}%"
    match = db.scalar(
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

    if not match:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                f"No exact match for '{clean_name}' was found in the lab database, and the AI "
                "component identification model is currently unavailable (under development)."
            ),
        )

    category_name = match.category.category_name if match.category else "Lab Component"
    availability_text = (
        f"In stock: {match.available_quantity} of {match.total_quantity} unit(s) at {match.location}."
        if match.available_quantity > 0
        else f"Currently out of stock (0 of {match.total_quantity} available at {match.location})."
    )
    ai_note = (
        "Image analysis was skipped because the AI model is still under development; "
        "showing verified lab database details for your text query."
        if has_image
        else "Matched directly from the Project DNA MySQL inventory database (AI model is under development)."
    )

    return SmartFinderResponse(
        ai_available=False,
        source="database",
        name=match.component_name,
        category=category_name,
        description=match.description or "Engineering component registered in the Project DNA lab catalog.",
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
        notes=f"{availability_text} {ai_note}",
        matched_component_id=match.id,
    )
