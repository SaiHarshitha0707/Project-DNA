from pydantic import BaseModel


class ComponentOut(BaseModel):
    id: int
    component_name: str
    category_id: int
    category_name: str
    description: str
    typical_project: str
    condition: str
    image_url: str
    total_quantity: int
    available_quantity: int
    location: str

    @classmethod
    def from_orm_model(cls, obj) -> "ComponentOut":
        return cls(
            id=obj.id,
            component_name=obj.component_name,
            category_id=obj.category_id,
            category_name=obj.category.category_name if obj.category else "Uncategorized",
            description=obj.description,
            typical_project=obj.typical_project,
            condition=obj.condition,
            image_url=obj.image_url,
            total_quantity=obj.total_quantity,
            available_quantity=obj.available_quantity,
            location=obj.location,
        )
