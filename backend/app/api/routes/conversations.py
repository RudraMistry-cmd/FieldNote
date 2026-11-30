from collections.abc import Callable
from typing import Annotated, TypeVar
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute

from app.models.conversations import Conversation, ConversationDetail, ConversationTitle, CreateConversation, SendMessage
from app.models.context import ContextPreview, ConversationContext, SummaryCorrection, SummaryRevision
from app.services.context import SummaryConflict
from app.services.conversations import ConversationArchived, ConversationNotFound, ConversationService

T = TypeVar("T")


class ConversationRoute(APIRoute):
    def get_route_handler(self) -> Callable:
        handler = super().get_route_handler()

        async def guard(request: Request) -> Response:
            try:
                return await handler(request)
            except RequestValidationError:
                raise HTTPException(422, "Invalid conversation request.") from None

        return guard


def conversation_router(default_service: ConversationService) -> APIRouter:
    container = APIRouter()
    router = APIRouter(prefix="/v1/conversations", tags=["conversations"], route_class=ConversationRoute)

    def get_service() -> ConversationService:
        return default_service

    # Keep the service factory local so tests can mount the real routes on an isolated database.
    service_dependency = Depends(get_service)

    def existing(operation: Callable[[], T]) -> T:
        try:
            return operation()
        except ConversationNotFound:
            raise HTTPException(404, "Conversation not found.") from None
        except ConversationArchived:
            raise HTTPException(409, "Restore this conversation before sending a message.") from None
        except SummaryConflict:
            raise HTTPException(409, "The summary changed. Reload it before editing.") from None

    @router.post("", status_code=201)
    def create(body: CreateConversation, service: ConversationService = service_dependency) -> Conversation:
        return service.create(body.title)

    @router.get("")
    def list_conversations(
        q: Annotated[str, Query(max_length=200)] = "",
        archived: bool = False,
        limit: Annotated[int, Query(ge=1, le=100)] = 50,
        service: ConversationService = service_dependency,
    ) -> list[Conversation]:
        return service.list(q.strip(), archived, limit)

    @router.get("/{conversation_id}")
    def get(conversation_id: UUID, service: ConversationService = service_dependency) -> ConversationDetail:
        return existing(lambda: service.get(conversation_id))

    @router.patch("/{conversation_id}")
    def rename(
        conversation_id: UUID, body: ConversationTitle, service: ConversationService = service_dependency,
    ) -> Conversation:
        return existing(lambda: service.update(conversation_id, title=body.title))

    @router.post("/{conversation_id}/messages", status_code=201)
    def send(
        conversation_id: UUID, body: SendMessage, service: ConversationService = service_dependency,
    ) -> ConversationDetail:
        return existing(lambda: service.send(conversation_id, body))

    @router.post("/{conversation_id}/archive")
    def archive(conversation_id: UUID, service: ConversationService = service_dependency) -> Conversation:
        return existing(lambda: service.update(conversation_id, archived=True))

    @router.post("/{conversation_id}/context")
    def preview(conversation_id: UUID, body: ContextPreview, service: ConversationService = service_dependency) -> ConversationContext:
        return existing(lambda: service.inspect_context(conversation_id, body.question, body.use_memory))

    @router.get("/{conversation_id}/summaries")
    def summaries(conversation_id: UUID, service: ConversationService = service_dependency) -> list[SummaryRevision]:
        return existing(lambda: service.summary_history(conversation_id))

    @router.post("/{conversation_id}/summaries/rebuild")
    def rebuild(conversation_id: UUID, service: ConversationService = service_dependency) -> SummaryRevision | None:
        return existing(lambda: service.rebuild_summary(conversation_id))

    @router.patch("/{conversation_id}/summary")
    def correct(conversation_id: UUID, body: SummaryCorrection, service: ConversationService = service_dependency) -> SummaryRevision:
        try:
            return existing(lambda: service.correct_summary(conversation_id, body.text, body.revision))
        except ValueError:
            raise HTTPException(422, "This correction cannot be retained as context.") from None

    @router.delete("/{conversation_id}/summary")
    def clear_summary(conversation_id: UUID, revision: Annotated[int, Query(ge=1)],
                      service: ConversationService = service_dependency) -> SummaryRevision:
        return existing(lambda: service.correct_summary(conversation_id, None, revision))

    @router.post("/{conversation_id}/restore")
    def restore(conversation_id: UUID, service: ConversationService = service_dependency) -> Conversation:
        return existing(lambda: service.update(conversation_id, archived=False))

    @router.delete("/{conversation_id}", status_code=204)
    def delete(conversation_id: UUID, service: ConversationService = service_dependency) -> None:
        existing(lambda: service.update(conversation_id, deleted=True))

    # Projects share the same SQLite store and research worker but live under
    # their own versioned namespace.  Keeping registration here avoids a
    # second application/router bootstrap path.
    from app.api.routes.projects import project_router
    from app.services.projects import ProjectService
    from app.storage.projects import ProjectStore
    from app.api.routes.graph import graph_router
    from app.services.graph import GraphService
    from app.api.routes.analysis import analysis_router
    from app.services.analysis import AnalysisService
    from app.storage.analysis import AnalysisStore
    from app.storage.graph import GraphStore
    container.include_router(router)
    container.include_router(project_router(ProjectService(ProjectStore(default_service.store.jobs))))
    path = default_service.store.jobs.path
    graph = GraphService(GraphStore(path))
    container.include_router(graph_router(graph))
    container.include_router(analysis_router(AnalysisService(AnalysisStore(path), graph)))
    return container
