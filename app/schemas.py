from datetime import datetime
from typing import Optional
from pydantic import BaseModel


class UserCreate(BaseModel):
    username: str
    email: str


class UserOut(BaseModel):
    id: int
    username: str
    email: str
    created_at: datetime
    deleted_at: Optional[datetime] = None
    is_deleted: bool = False

    model_config = {"from_attributes": True}


class PostCreate(BaseModel):
    title: str
    body: Optional[str] = None
    author_id: int


class PostOut(BaseModel):
    id: int
    title: str
    body: Optional[str]
    author_id: int
    created_at: datetime
    deleted_at: Optional[datetime] = None

    model_config = {"from_attributes": True}
