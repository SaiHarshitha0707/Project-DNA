from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload

from ..database import get_db
from ..dependencies.auth import get_current_user, require_admin
from ..models import BorrowRequest, Category, Component, User
from ..schemas.component import ComponentOut
from ..services.supabase_storage import upload_component_image

router = APIRouter(prefix="/components", tags=["Components"])

DEFAULT_PLACEHOLDER_IMAGE = "https://placehold.co/600x400/f0f4ee/17613f?text=Component"


def _resolve_category(db: Session, category_id: int | None, category_name: str) -> Category:
    if category_id is not None:
        cat = db.get(Category, category_id)
        if not cat:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found.")
        return cat

    clean_name = category_name.strip()
    if not clean_name:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Category is required.")

    cat = db.scalar(select(Category).where(Category.category_name == clean_name))
    if not cat:
        cat = Category(category_name=clean_name, description="")
        db.add(cat)
        db.flush()
    return cat


def _query_components(
    db: Session,
    q: str = "",
    category: str = "all",
    category_id: int | None = None,
    availability: str = "all",
) -> list[ComponentOut]:
    stmt = (
        select(Component)
        .join(Component.category)
        .options(joinedload(Component.category))
        .order_by(Component.id.asc())
    )

    if q.strip():
        pattern = f"%{q.strip()}%"
        filters = [
            Component.component_name.ilike(pattern),
            Component.description.ilike(pattern),
            Category.category_name.ilike(pattern),
        ]
        if q.strip().isdigit():
            filters.append(Component.id == int(q.strip()))
        stmt = stmt.where(or_(*filters))

    if category_id is not None:
        stmt = stmt.where(Component.category_id == category_id)
    elif category and category != "all":
        stmt = stmt.where(Category.category_name == category)

    if availability == "available":
        stmt = stmt.where(Component.available_quantity > 0)
    elif availability == "out":
        stmt = stmt.where(Component.available_quantity == 0)

    items = db.scalars(stmt).all()
    return [ComponentOut.from_orm_model(c) for c in items]


@router.get("", response_model=list[ComponentOut])
def list_components(
    q: str = Query(default=""),
    category: str = Query(default="all"),
    category_id: int | None = Query(default=None),
    availability: str = Query(default="all"),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """Browse and filter lab components."""
    return _query_components(db, q=q, category=category, category_id=category_id, availability=availability)


@router.get("/search", response_model=list[ComponentOut])
def search_components(
    q: str = Query(default=""),
    category: str = Query(default="all"),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """Search components by name, description, or category."""
    return _query_components(db, q=q, category=category)


@router.get("/{component_id}", response_model=ComponentOut)
def get_component(
    component_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """Retrieve full details for a single component."""
    comp = db.scalar(
        select(Component)
        .options(joinedload(Component.category))
        .where(Component.id == component_id)
    )
    if not comp:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Component not found.")
    return ComponentOut.from_orm_model(comp)


@router.post("", response_model=ComponentOut, status_code=status.HTTP_201_CREATED)
async def create_component(
    component_name: str = Form(..., min_length=1, max_length=160),
    category_id: int | None = Form(default=None),
    category_name: str = Form(default=""),
    total_quantity: int = Form(..., ge=0),
    location: str = Form(default="Central Lab · Shelf A"),
    description: str = Form(default=""),
    typical_project: str = Form(default=""),
    condition: str = Form(default="Good"),
    image_url: str = Form(default=""),
    image_file: UploadFile | None = File(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    """Add a new component to inventory (admin only). Uploads images to Supabase Storage."""
    category = _resolve_category(db, category_id, category_name)

    resolved_image = image_url.strip() or DEFAULT_PLACEHOLDER_IMAGE
    if image_file and image_file.filename:
        resolved_image = await upload_component_image(image_file)

    comp = Component(
        component_name=component_name.strip(),
        category_id=category.id,
        description=description.strip(),
        typical_project=typical_project.strip(),
        condition=condition.strip() or "Good",
        image_url=resolved_image,
        total_quantity=total_quantity,
        available_quantity=total_quantity,
        location=location.strip() or "Central Lab · Shelf A",
    )
    db.add(comp)
    db.commit()

    loaded = db.scalar(
        select(Component).options(joinedload(Component.category)).where(Component.id == comp.id)
    )
    return ComponentOut.from_orm_model(loaded)


@router.put("/{component_id}", response_model=ComponentOut)
async def update_component(
    component_id: int,
    component_name: str = Form(..., min_length=1, max_length=160),
    category_id: int | None = Form(default=None),
    category_name: str = Form(default=""),
    available_quantity: int = Form(..., ge=0),
    location: str = Form(default="Central Lab · Shelf A"),
    description: str = Form(default=""),
    typical_project: str = Form(default=""),
    condition: str = Form(default="Good"),
    image_url: str = Form(default=""),
    image_file: UploadFile | None = File(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    """Update component metadata, quantity, location, or image (admin only)."""
    comp = db.get(Component, component_id)
    if not comp:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Component not found.")

    category = _resolve_category(db, category_id, category_name)

    if image_file and image_file.filename:
        comp.image_url = await upload_component_image(image_file)
    elif image_url.strip():
        comp.image_url = image_url.strip()

    borrowed_units = max(0, comp.total_quantity - comp.available_quantity)
    comp.component_name = component_name.strip()
    comp.category_id = category.id
    comp.available_quantity = available_quantity
    comp.total_quantity = available_quantity + borrowed_units
    comp.location = location.strip() or "Central Lab · Shelf A"
    comp.description = description.strip()
    comp.typical_project = typical_project.strip()
    comp.condition = condition.strip() or "Good"

    db.commit()
    loaded = db.scalar(
        select(Component).options(joinedload(Component.category)).where(Component.id == comp.id)
    )
    return ComponentOut.from_orm_model(loaded)


@router.delete("/{component_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_component(
    component_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    """Delete a component if no units are currently borrowed out (admin only)."""
    comp = db.get(Component, component_id)
    if not comp:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Component not found.")

    active_loan = db.scalar(
        select(BorrowRequest).where(
            BorrowRequest.component_id == component_id,
            BorrowRequest.request_status.in_(["Approved", "Issued"]),
        )
    )
    if active_loan:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot delete a component that currently has borrowed units checked out.",
        )

    db.delete(comp)
    db.commit()
