from pathlib import Path
from uuid import uuid4

import pytest

from app.models.conversations import SendMessage
from app.models.projects import (
    ProjectAttachConversation, ProjectCreate, ProjectFindingCreate, ProjectInstructions,
    ProjectConversionRequest, ProjectLinkResearch, ProjectMemoryCreate, ProjectNoteCreate, ProjectPatch,
)
from app.services.conversations import ConversationService
from app.services.projects import ProjectInvalidLink, ProjectNotFound, ProjectService
from app.storage.conversations import ConversationStore
from app.storage.projects import ProjectStore
from app.services.research_jobs import PersistentResearchJobStore


@pytest.fixture
def project_services(tmp_path: Path):
    jobs = PersistentResearchJobStore(tmp_path / "projects.sqlite3")
    conversations = ConversationService(ConversationStore(jobs))
    projects = ProjectService(ProjectStore(jobs))
    return jobs, conversations, projects


def test_project_lifecycle_artifacts_and_restart_persistence(project_services):
    jobs, conversations, projects = project_services
    project = projects.create(ProjectCreate(title="Async systems", instructions="Prefer official Python documentation."))
    assert project.instructions == "Prefer official Python documentation."
    project = projects.patch(project.id, ProjectPatch(description="A bounded research notebook."))
    assert project.description == "A bounded research notebook."
    project = projects.update_instructions(project.id, ProjectInstructions(text="Use primary sources and state uncertainty."))
    assert "uncertainty" in project.instructions
    note = projects.create_note(project.id, ProjectNoteCreate(title="Open question", text="Compare task and thread context."))
    finding = projects.save_finding(project.id, ProjectFindingCreate(claim="Context is task-local.", status="verified"))
    memory = projects.save_memory(project.id, ProjectMemoryCreate(text="User prefers concise examples."))
    assert projects.get(project.id).note_count == 1
    assert projects.get(project.id).finding_count == 1
    assert projects.get(project.id).memory_count == 1
    reopened = ProjectService(ProjectStore(PersistentResearchJobStore(jobs.path)))
    detail = reopened.get(project.id)
    assert detail.title == "Async systems"
    assert detail.notes[0].id == note.id
    assert detail.findings[0].id == finding.id
    assert detail.memory[0].id == memory.id


def test_project_delete_removes_artifacts_and_preserves_global_research(project_services):
    jobs, conversations, projects = project_services
    project = projects.create(ProjectCreate(title="Retention boundary"))
    note = projects.create_note(project.id, ProjectNoteCreate(title="Private note", text="Private body"))
    finding = projects.save_finding(project.id, ProjectFindingCreate(claim="A saved finding", status="verified"))
    memory = projects.save_memory(project.id, ProjectMemoryCreate(text="Private preference"))
    global_conversation = conversations.create("Existing global conversation")
    global_turn = conversations.send(global_conversation.id, SendMessage(text="Global question"))
    global_job = global_turn.messages[-1].research_run_id
    projects.convert(project.id, ProjectConversionRequest(conversation_id=global_conversation.id,
        include_sources=False, include_findings=False))
    owned_conversation = conversations.create("Project conversation")
    owned_turn = conversations.send(owned_conversation.id, SendMessage(text="Project question", project_id=project.id))
    owned_job = owned_turn.messages[-1].research_run_id
    with pytest.raises(ProjectInvalidLink, match="reserved"):
        projects.attach_conversation(project.id, ProjectAttachConversation(
            conversation_id=global_conversation.id, provenance="conversation-message"))
    assert projects.attach_conversation(project.id, ProjectAttachConversation(
        conversation_id=owned_conversation.id)).provenance == "conversation-message"
    projects.link_research(project.id, ProjectLinkResearch(job_id=global_job))
    with projects.store.connection(write=True) as connection:
        connection.execute("""INSERT INTO project_sources(id,project_id,source_id,url,title,domain,pinned_at)
            VALUES(?,?,?,?,?,?,?)""", (str(uuid4()), str(project.id), "source", "https://example.org/",
                                     "Private source", "example.org", "2026-01-01T00:00:00+00:00"))

    projects.delete(project.id)
    projects.delete(project.id)  # interrupted cleanup can be retried safely
    with pytest.raises(ProjectNotFound):
        projects.get(project.id)
    with pytest.raises(LookupError):
        conversations.get(owned_conversation.id)
    assert conversations.get(global_conversation.id).id == global_conversation.id
    assert [item.id for item in conversations.list("", False, 10)] == [global_conversation.id]
    assert jobs.get(global_job) is not None and jobs.get(owned_job) is not None
    with projects.store.connection() as connection:
        assert connection.execute("SELECT deleted FROM projects WHERE id=?", (str(project.id),)).fetchone()[0] == 1
        assert connection.execute("SELECT project_id FROM conversations WHERE id=?", (str(global_conversation.id),)).fetchone()[0] is None
        assert connection.execute("SELECT 1 FROM conversation_messages WHERE conversation_id=?", (str(owned_conversation.id),)).fetchone() is None
        assert connection.execute("SELECT 1 FROM conversation_messages WHERE conversation_id=?", (str(global_conversation.id),)).fetchone() is not None
        assert connection.execute("SELECT 1 FROM project_notes WHERE id=?", (str(note.id),)).fetchone() is None
        assert connection.execute("SELECT 1 FROM project_findings WHERE id=?", (str(finding.id),)).fetchone() is None
        assert connection.execute("SELECT 1 FROM project_memory WHERE id=?", (str(memory.id),)).fetchone() is None
        for table in ("project_sources", "project_conversions", "project_conversations", "project_research_runs"):
            assert connection.execute(f"SELECT 1 FROM {table} WHERE project_id=?", (str(project.id),)).fetchone() is None


def test_project_conversation_scope_and_conversion_provenance(project_services):
    jobs, conversations, projects = project_services
    project = projects.create(ProjectCreate(title="Scoped notebook"))
    global_conversation = conversations.create("Global")
    attached = projects.attach_conversation(project.id, ProjectAttachConversation(conversation_id=global_conversation.id))
    assert attached.project_id == project.id
    sent = conversations.send(global_conversation.id, SendMessage(text="Use the project notes.", project_id=project.id))
    run = jobs.get(sent.messages[-1].research_run_id)
    assert run is not None
    assert run.request.project_context == ()
    assert projects.get(project.id).conversation_count == 1
    assert projects.get(project.id).conversations[0].title == "Global"
    converted = projects.convert(project.id, ProjectConversionRequest(conversation_id=global_conversation.id, message_ids=[sent.messages[0].id], include_sources=False, include_findings=False))
    assert converted.selected["message_ids"] == [str(sent.messages[0].id)]
    assert converted.selected["provenance"].startswith("Selective import")


def test_global_list_excludes_either_project_ownership_record(project_services):
    _, conversations, projects = project_services
    project = projects.create(ProjectCreate(title="Scoped notebook"))
    unscoped = conversations.create("Unscoped")
    column_only = conversations.create("Column scoped")
    link_only = conversations.create("Link scoped")
    projects.attach_conversation(project.id, ProjectAttachConversation(conversation_id=column_only.id))
    projects.attach_conversation(project.id, ProjectAttachConversation(conversation_id=link_only.id))
    with conversations.store.connection(write=True) as connection:
        connection.execute("DELETE FROM project_conversations WHERE conversation_id=?", (str(column_only.id),))
        connection.execute("UPDATE conversations SET project_id=NULL WHERE id=?", (str(link_only.id),))
    assert [item.id for item in conversations.list("", False, 10)] == [unscoped.id]
    assert conversations.list("Link scoped", False, 10) == []


def test_project_isolation_and_invalid_links(project_services):
    jobs, conversations, projects = project_services
    first = projects.create(ProjectCreate(title="First"))
    second = projects.create(ProjectCreate(title="Second"))
    conversation = conversations.create("Conversation")
    projects.attach_conversation(first.id, ProjectAttachConversation(conversation_id=conversation.id))
    with pytest.raises(ProjectInvalidLink):
        projects.attach_conversation(second.id, ProjectAttachConversation(conversation_id=conversation.id))
    context = projects.context(first.id)
    assert context.project_id == first.id
    assert projects.context(second.id).snippets == ()
    with pytest.raises(ProjectInvalidLink):
        projects.link_research(first.id, ProjectLinkResearch(job_id=uuid4()))
    projects.delete(first.id)
    with pytest.raises(ProjectNotFound):
        projects.get(first.id)
    assert projects.list()[0].id == second.id
