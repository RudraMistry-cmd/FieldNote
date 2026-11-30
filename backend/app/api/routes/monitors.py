from collections.abc import Callable
from typing import TypeVar
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from app.api.routes.conversations import ConversationRoute
from app.models.monitors import Monitor, MonitorCheck, MonitorInput
from app.services.monitors import MonitorLimit, MonitorService

T = TypeVar("T")


class MonitorControl(BaseModel):
    model_config = ConfigDict(extra="forbid")
    paused: bool | None = None
    minimum_changes: int | None = Field(default=None, ge=1, le=10)


def monitor_router(service: MonitorService) -> APIRouter:
    router = APIRouter(prefix="/v1/monitors", tags=["monitors"], route_class=ConversationRoute)

    def existing(operation: Callable[[], T]) -> T:
        try:
            return operation()
        except LookupError:
            raise HTTPException(404, "Monitor, project, or check not found.") from None
        except MonitorLimit as error:
            raise HTTPException(409, str(error)) from None

    @router.get("")
    def list_monitors() -> list[Monitor]:
        return service.list()

    @router.post("", status_code=201)
    def create(body: MonitorInput) -> Monitor:
        return existing(lambda: service.create(body))

    @router.patch("/{key}")
    def control(key: UUID, body: MonitorControl) -> Monitor:
        return existing(lambda: service.control(key, paused=body.paused, minimum_changes=body.minimum_changes))

    @router.delete("/{key}", status_code=204)
    def delete(key: UUID) -> None:
        existing(lambda: service.control(key, delete=True))

    @router.get("/{key}/checks")
    def checks(key: UUID) -> list[MonitorCheck]:
        return existing(lambda: service.history(key))

    @router.post("/{key}/checks/{check_id}/read")
    def mark_read(key: UUID, check_id: UUID) -> MonitorCheck:
        return existing(lambda: service.mark_read(key, check_id))

    return router
