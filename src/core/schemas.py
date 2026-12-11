from typing import Generic, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


class Envelope(BaseModel, Generic[T]):
    status: str = "success"
    message: str = ""
    data: T


class ListMeta(BaseModel):
    total: int
    limit: int
    offset: int


class ListEnvelope(BaseModel, Generic[T]):
    status: str = "success"
    message: str = ""
    data: list[T]
    meta: ListMeta


class FailureEnvelope(BaseModel):
    status: str = "failure"
    message: str
    err_code: str
