
import base64
import json
import re

import httpx
from fastapi import HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload

from ..config import settings
from ..models import Category, Component
from ..schemas.smart_finder import SmartFinderResponse


HF_MODEL = "Qwen/Qwen2.5-VL-3B-Instruct"
HF_URL = "https://router.huggingface.co/v1/chat/completions"

def ask_colab_rag(query: str) -> str:
    if not settings.colab_rag_url or not settings.colab_rag_api_key:
        raise HTTPException(
            status_code=503,
            detail="Colab RAG service is not configured."
        )

    try:
        response = httpx.post(
            f"{settings.colab_rag_url.rstrip('/')}/explain",
            headers={
                "X-API-Key": settings.colab_rag_api_key
            },
            json={"query": query},
            timeout=120
        )

        response.raise_for_status()
        answer = response.json().get("answer", "")

        if not answer:
            raise HTTPException(
                status_code=503,
                detail="Qwen3 returned an empty answer."
            )

        return answer

    except httpx.TimeoutException:
        raise HTTPException(
            status_code=504,
            detail="Qwen3 took too long to respond."
        )

    except httpx.HTTPStatusError as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Colab AI service returned error {exc.response.status_code}."
        )

    except httpx.RequestError:
        raise HTTPException(
            status_code=503,
            detail="Could not connect to the Colab AI service."
        )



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
        .order_by(
            Component.available_quantity.desc(),
            Component.id.asc()
        )
    )


def identify_component_with_ai(image_bytes: bytes, image_type: str, hint: str):
    if not settings.hf_token:
        raise HTTPException(
            status_code=503,
            detail="Hugging Face token is missing from backend configuration."
        )

    if image_type not in ("image/jpeg", "image/png", "image/webp"):
        raise HTTPException(
            status_code=400,
            detail="Please upload a JPG, PNG, or WEBP image."
        )

    encoded_image = base64.b64encode(image_bytes).decode("utf-8")
    image_url = f"data:{image_type};base64,{encoded_image}"

    prompt = f"""
    Identify the electronic or engineering component in this image.

    User's optional name hint: {hint or "None"}

    Return ONLY valid JSON with these keys:
    {{
        "name": "component name",
        "category": "component category",
        "description": "simple explanation of what it does",
        "applications": ["application 1", "application 2"],
        "project_ideas": ["project idea 1", "project idea 2"],
        "confidence": "high, medium, or low"
    }}

    Be honest if the image is unclear.
    Do not invent a component name when you cannot identify it.
    Do not provide stock quantities or availability.
    """

    payload = {
        "model": HF_MODEL,
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {
                        "type": "image_url",
                        "image_url": {"url": image_url}
                    }
                ]
            }
        ],
        "max_tokens": 500,
        "temperature": 0.2
    }

    
    try:
        response = httpx.post(
            HF_URL,
            headers={
                "Authorization": f"Bearer {settings.hf_token}",
                "Content-Type": "application/json"
            },
            json=payload,
            timeout=90
        )
        response.raise_for_status()

        result = response.json()
        content = result["choices"][0]["message"]["content"]

        if isinstance(content, list):
            content = "".join(
                part.get("text", "")
                for part in content
                if isinstance(part, dict)
            )

        content = re.sub(
            r"^```(?:json)?\s*|\s*```$",
            "",
            content.strip()
        )

        return json.loads(content)

    except httpx.TimeoutException:
        raise HTTPException(
            status_code=504,
            detail="The AI service took too long to respond. Please try again."
        )

    except httpx.HTTPStatusError as exc:
        error_message = exc.response.text[:500]
        raise HTTPException(
            status_code=503,
            detail=f"Hugging Face error {exc.response.status_code}: {error_message}"
        )

    except (httpx.RequestError, KeyError, ValueError, TypeError):
        raise HTTPException(
            status_code=503,
            detail="Could not get a valid identification from the AI service."
        )



def lookup_component_in_database(
    db: Session,
    component_name: str,
    has_image: bool,
    image_bytes: bytes | None = None,
    image_type: str | None = None,
) -> SmartFinderResponse:

    clean_name = component_name.strip()

    if has_image and image_bytes:
        ai_result = identify_component_with_ai(
            image_bytes,
            image_type or "",
            clean_name
        )

        name = str(ai_result.get("name", "Unknown component"))
        category = str(ai_result.get("category", "Unidentified"))
        description = str(ai_result.get("description", "No description available."))
        applications = ai_result.get("applications", [])
        project_ideas = ai_result.get("project_ideas", [])
        confidence = str(ai_result.get("confidence", "medium")).lower()

        if not isinstance(applications, list):
            applications = []

        if not isinstance(project_ideas, list):
            project_ideas = []

        if confidence == "low" or name.lower() in (
            "unknown",
            "unidentified",
            "unable to identify"
        ):
            return SmartFinderResponse(
                ai_available=True,
                source="ai",
                name="Unable to identify confidently",
                category="Uncertain",
                description="The image is unclear. Please upload a clearer image.",
                applications=[],
                project_ideas=[],
                notes="No inventory match was confirmed."
            )

        match = find_component(db, name)

        if not match and clean_name:
            match = find_component(db, clean_name)

        if match:
            category = (
                match.category.category_name
                if match.category else category
            )

            availability = (
                f"In stock: {match.available_quantity} of "
                f"{match.total_quantity} unit(s) at {match.location}."
                if match.available_quantity > 0
                else f"Currently out of stock: 0 of "
                     f"{match.total_quantity} available at {match.location}."
            )

            return SmartFinderResponse(
                ai_available=True,
                source="ai+database",
                name=match.component_name,
                category=category,
                description=description,
                applications=applications,
                project_ideas=project_ideas,
                image_url=match.image_url or None,
                notes=f"{availability} Inventory verified from MySQL.",
                matched_component_id=match.id
            )

        return SmartFinderResponse(
            ai_available=True,
            source="ai",
            name=name,
            category=category,
            description=description,
            applications=applications,
            project_ideas=project_ideas,
            notes="This component was identified by AI but was not found in the Project DNA inventory. Stock availability is unknown."
        )

   
    if not clean_name:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please enter a component name or upload an image."
        )

    # Get the explanation from Qwen3 + FAISS through Colab
    ai_answer = ask_colab_rag(clean_name)

    # Verify component details using MySQL
    match = find_component(db, clean_name)

    if not match:
        return SmartFinderResponse(
            ai_available=True,
            source="ai",
            name=clean_name,
            category="Engineering Component",
            description=ai_answer,
            applications=[],
            project_ideas=[],
            notes="AI explanation provided. No matching component was found in MySQL inventory."
        )

    category_name = (
        match.category.category_name
        if match.category else "Lab Component"
    )

    availability_text = (
        f"In stock: {match.available_quantity} of "
        f"{match.total_quantity} unit(s) at {match.location}."
        if match.available_quantity > 0
        else f"Currently out of stock: 0 of "
             f"{match.total_quantity} available at {match.location}."
    )

    return SmartFinderResponse(
        ai_available=True,
        source="ai+database",
        name=match.component_name,
        category=category_name,
        description=ai_answer,
        applications=[
            category_name,
            f"Lab storage: {match.location}",
            f"Condition: {match.condition}"
        ],
        project_ideas=[
            match.typical_project or "Custom engineering prototype",
            "Check Explore Components for compatible sensors and controllers"
        ],
        image_url=match.image_url or None,
        notes=f"{availability_text} Inventory verified from MySQL.",
        matched_component_id=match.id
    )
