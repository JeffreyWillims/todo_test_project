from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class CategorySchema(BaseModel):
    id: str
    name: str
    slug: str


class TaskSchema(BaseModel):
    id: str
    title: str
    description: Optional[str] = ""
    status: str
    deadline_at: Optional[datetime] = None
    # Заглушка, чтобы не падать на .name
    category: Optional[CategorySchema] = Field(
        default=CategorySchema(id="", name="Без категории", slug="")
    )

    @property
    def category_name(self) -> str:
        if self.category and self.category.id:  # Проверяем, что это не заглушка
            return self.category.name
        return "Без категории"
