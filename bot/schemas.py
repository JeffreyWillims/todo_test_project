from datetime import datetime
from typing import Optional

from pydantic import BaseModel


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
    category: Optional[CategorySchema] = None  # Nested object

    # Валидатор, если нужно форматировать дату для вывода
    @property
    def is_overdue(self) -> bool:
        if self.deadline_at:
            return self.deadline_at < datetime.now(self.deadline_at.tzinfo)
        return False
