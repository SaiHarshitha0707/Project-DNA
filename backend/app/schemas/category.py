from pydantic import BaseModel, Field


class CategoryCreate(BaseModel):
    category_name: str = Field(min_length=2, max_length=80)
    description: str = Field(default="", max_length=500)


class CategoryUpdate(BaseModel):
    category_name: str | None = Field(default=None, min_length=2, max_length=80)
    description: str | None = Field(default=None, max_length=500)


class CategoryOut(BaseModel):
    id: int
    category_name: str
    description: str

    model_config = {"from_attributes": True}
