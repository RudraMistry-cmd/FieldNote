"""Versioned project workspace API."""

from collections.abc import Callable
from typing import Annotated, TypeVar
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query

from app.models.projects import (
    Project, ProjectAttachConversation, ProjectConversion, ProjectConversionRequest,
    ProjectCreate, ProjectDetail, ProjectFinding, ProjectFindingCreate, ProjectInstructions,
    ProjectLinkResearch, ProjectMemory, ProjectMemoryCorrection, ProjectMemoryCreate, ProjectNote, ProjectNoteCreate,
    ProjectPatch, ProjectPinSource, ProjectSource,
)
from app.services.projects import ProjectInvalidLink, ProjectNotFound, ProjectService
from app.services.context import SummaryConflict

T = TypeVar("T")


def project_router(default_service: ProjectService) -> APIRouter:
    router = APIRouter(prefix="/v1/projects", tags=["projects"])

    def get_service() -> ProjectService:
        return default_service

    dependency = Depends(get_service)

    def existing(operation: Callable[[], T]) -> T:
        try:
            return operation()
        except ProjectNotFound:
            raise HTTPException(404, "Project not found.") from None
        except ProjectInvalidLink as error:
            raise HTTPException(422, str(error)) from None
        except SummaryConflict:
            raise HTTPException(409, "Memory changed. Reload before editing.") from None

    @router.post("", status_code=201)
    def create(body: ProjectCreate, service: ProjectService = dependency) -> Project:
        return service.create(body)

    @router.get("")
    def list_projects(
        q: Annotated[str, Query(max_length=200)] = "",
        archived: bool = False,
        limit: Annotated[int, Query(ge=1, le=100)] = 50,
        service: ProjectService = dependency,
    ) -> list[Project]:
        return service.list(archived=archived, query=q.strip(), limit=limit)

    @router.get("/{project_id}")
    def get(project_id: UUID, service: ProjectService = dependency) -> ProjectDetail:
        return existing(lambda: service.get(project_id))

    @router.patch("/{project_id}")
    def patch(project_id: UUID, body: ProjectPatch, service: ProjectService = dependency) -> Project:
        return existing(lambda: service.patch(project_id, body))

    @router.delete("/{project_id}", status_code=204)
    def delete(project_id: UUID, service: ProjectService = dependency) -> None:
        existing(lambda: service.delete(project_id))

    @router.put("/{project_id}/instructions")
    def instructions(project_id: UUID, body: ProjectInstructions, service: ProjectService = dependency) -> Project:
        return existing(lambda: service.update_instructions(project_id, body))

    @router.post("/{project_id}/conversations")
    def attach_conversation(project_id: UUID, body: ProjectAttachConversation, service: ProjectService = dependency):
        return existing(lambda: service.attach_conversation(project_id, body))

    @router.delete("/{project_id}/conversations/{conversation_id}", status_code=204)
    def detach_conversation(project_id: UUID, conversation_id: UUID, service: ProjectService = dependency) -> None:
        existing(lambda: service.detach_conversation(project_id, conversation_id))

    @router.post("/{project_id}/research-runs")
    def link_research(project_id: UUID, body: ProjectLinkResearch, service: ProjectService = dependency):
        return existing(lambda: service.link_research(project_id, body))

    @router.post("/{project_id}/sources")
    def pin_source(project_id: UUID, body: ProjectPinSource, service: ProjectService = dependency) -> ProjectSource:
        return existing(lambda: service.pin_source(project_id, body.job_id, body.source_id))

    @router.delete("/{project_id}/sources/{source_id}", status_code=204)
    def unpin_source(project_id: UUID, source_id: str, service: ProjectService = dependency) -> None:
        return existing(lambda: service.unpin_source(project_id, source_id))

    @router.post("/{project_id}/findings", status_code=201)
    def save_finding(project_id: UUID, body: ProjectFindingCreate, service: ProjectService = dependency) -> ProjectFinding:
        return existing(lambda: service.save_finding(project_id, body))

    @router.delete("/{project_id}/findings/{finding_id}", status_code=204)
    def remove_finding(project_id: UUID, finding_id: UUID, service: ProjectService = dependency) -> None:
        return existing(lambda: service.remove_finding(project_id, finding_id))

    @router.post("/{project_id}/notes", status_code=201)
    def create_note(project_id: UUID, body: ProjectNoteCreate, service: ProjectService = dependency) -> ProjectNote:
        return existing(lambda: service.create_note(project_id, body))

    @router.put("/{project_id}/notes/{note_id}")
    def update_note(project_id: UUID, note_id: UUID, body: ProjectNoteCreate, service: ProjectService = dependency) -> ProjectNote:
        return existing(lambda: service.update_note(project_id, note_id, body))

    @router.delete("/{project_id}/notes/{note_id}", status_code=204)
    def delete_note(project_id: UUID, note_id: UUID, service: ProjectService = dependency) -> None:
        return existing(lambda: service.delete_note(project_id, note_id))

    @router.post("/{project_id}/memory", status_code=201)
    def save_memory(project_id: UUID, body: ProjectMemoryCreate, service: ProjectService = dependency) -> ProjectMemory:
        return existing(lambda: service.save_memory(project_id, body))

    @router.delete("/{project_id}/memory/{memory_id}", status_code=204)
    def delete_memory(project_id: UUID, memory_id: UUID, service: ProjectService = dependency) -> None:
        return existing(lambda: service.delete_memory(project_id, memory_id))

    @router.patch("/{project_id}/memory/{memory_id}")
    def correct_memory(project_id: UUID, memory_id: UUID, body: ProjectMemoryCorrection,
                       service: ProjectService = dependency) -> ProjectMemory:
        return existing(lambda: service.correct_memory(project_id, memory_id, body))

    @router.post("/{project_id}/convert", status_code=201)
    def convert(project_id: UUID, body: ProjectConversionRequest, service: ProjectService = dependency) -> ProjectConversion:
        return existing(lambda: service.convert(project_id, body))

    @router.get("/{project_id}/context")
    def context(project_id: UUID, service: ProjectService = dependency):
        return existing(lambda: service.context(project_id))

    return router
