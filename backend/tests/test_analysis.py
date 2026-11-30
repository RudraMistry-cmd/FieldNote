from pathlib import Path
from uuid import uuid4
import pytest

from app.models.analysis import AnalysisKind, AnalysisRequest
from app.models.graph import Claim, ClaimStatus
from app.services.analysis import AnalysisService
from app.services.graph import GraphService
from app.storage.analysis import AnalysisStore
from app.storage.graph import GraphStore
from app.models.graph import EvidenceEdge
from app.workspace_admin import initialize, export_workspace, restore_workspace
from datetime import UTC, datetime


def _service(tmp_path: Path):
    graph = GraphService(GraphStore(tmp_path / "graph.db"))
    one = Claim(id=uuid4(), text="SQLite uses a file database", status=ClaimStatus.VERIFIED, confidence=1, recorded_at=datetime.now(UTC), provenance="test", revision=1)
    two = Claim(id=uuid4(), text="PostgreSQL supports server processes", status=ClaimStatus.CORROBORATED, confidence=.8, recorded_at=datetime.now(UTC), provenance="test", revision=1)
    graph.store.upsert_claim(one); graph.store.upsert_claim(two)
    return AnalysisService(AnalysisStore(tmp_path / "analysis.db"), graph), one, two


def test_comparison_is_deterministic_and_replayable(tmp_path: Path):
    service, one, two = _service(tmp_path)
    request = AnalysisRequest(kind=AnalysisKind.COMPARISON, title="Databases", claim_ids=[one.id, two.id], dimensions=["architecture"])
    result = service.create(request)
    replay = service.replay(result.id)
    assert result.recipe.input_checksum == replay.recipe.input_checksum
    assert result.values == replay.values
    assert result.citations == [one.id, two.id]


def test_missing_data_and_scenario_are_labeled(tmp_path: Path):
    service, _, _ = _service(tmp_path)
    result = service.create(AnalysisRequest(kind=AnalysisKind.HYPOTHESIS, title="Can it scale?", question="Can it scale?"))
    assert result.values["testable"] is False
    assert result.limitations
    scenario = service.create(AnalysisRequest(kind=AnalysisKind.SCENARIO, title="If traffic doubles"))
    assert any("scenario" in x.lower() for x in scenario.limitations)


def test_artifact_keeps_claim_references(tmp_path: Path):
    service, one, _ = _service(tmp_path)
    result = service.create(AnalysisRequest(kind=AnalysisKind.COMPARISON, title="Comparison", claim_ids=[one.id]))
    artifact = service.artifact(result)
    assert artifact.source_claim_ids == [one.id]
    assert "SQLite" in artifact.content


def test_replay_pins_revision_and_source_content_after_graph_changes(tmp_path):
    service, one, _ = _service(tmp_path)
    edge = EvidenceEdge(id=uuid4(), claim_id=one.id, source_id="manual", source_url="https://example.org/manual",
                        excerpt="SQLite uses a file database.")
    service.graph.store.add_edge(edge)
    request = AnalysisRequest(kind="comparison", title="Databases", question="How do they store data?",
                              dimensions=["storage, redundancy"], assumptions=["Small database"], claim_ids=[one.id])
    original = service.create(request)
    service.graph.store.upsert_claim(one.model_copy(update={"status": ClaimStatus.CORROBORATED}))
    service.graph.store.add_edge(edge.model_copy(update={"id": uuid4(), "excerpt": "Updated text."}))
    with service.graph.store._connection() as connection:
        connection.execute("UPDATE graph_claims SET text=? WHERE id=?", ("Revised database description.", str(one.id)))
    assert service.replay(original.id).values == original.values
    assert original.recipe.inputs.claims[0].evidence == (edge,)
    assert original.recipe.input_revision_ids[0] != one.id
    assert service.create(request).recipe.input_checksum != original.recipe.input_checksum


@pytest.mark.parametrize("changes", [{"question": "Different question"}, {"dimensions": ["Different dimension"]}])
def test_changed_pinned_inputs_fail_without_writing_replay(tmp_path, changes):
    service, one, _ = _service(tmp_path)
    result = service.create(AnalysisRequest(kind="comparison", title="Databases", claim_ids=[one.id]))
    inputs = result.recipe.inputs
    changed = inputs.model_copy(update={"request": inputs.request.model_copy(update=changes)})
    recipe = result.recipe.model_copy(update={"inputs": changed})
    service.store.save(result.model_copy(update={"recipe": recipe}))
    with pytest.raises(ValueError, match="changed"):
        service.replay(result.id)
    assert len(service.store.list()) == 1


def test_missing_and_out_of_scope_inputs_are_reported(tmp_path):
    service, one, _ = _service(tmp_path)
    project = uuid4()
    stored, _ = service.graph.store.upsert_claim(one.model_copy(update={"id": uuid4(), "project_id": project}))
    result = service.create(AnalysisRequest(kind="hypothesis", title="Check evidence", claim_ids=[stored.id, one.id],
                                            project_id=project))
    assert result.values["testable"] is False and result.values["evaluation_status"] == "not_evaluated"
    assert result.citations == [stored.id]
    with pytest.raises(KeyError):
        service.replay(result.id)
    with pytest.raises(ValueError, match="unavailable"):
        service.replay(result.id, project)


def test_backup_preserves_pinned_analysis_inputs(tmp_path):
    from app.storage.research_jobs import SqliteResearchJobStore

    workspace = tmp_path / "original"
    initialize("audit-seat", workspace)
    path = workspace / "workspace.sqlite3"
    SqliteResearchJobStore(path)
    service, claim, _ = _service(tmp_path)
    same_db = AnalysisService(AnalysisStore(path), service.graph)
    result = same_db.create(AnalysisRequest(kind="comparison", title="Pinned", claim_ids=[claim.id]))
    backup = tmp_path / "export.sqlite3"
    export_workspace(workspace, backup)
    recovered = tmp_path / "recovered"
    initialize("audit-seat", recovered)
    restore_workspace(backup, recovered)
    reopened = AnalysisService(AnalysisStore(recovered / "workspace.sqlite3"), service.graph)
    replay = reopened.replay(result.id)
    assert replay.values == result.values
    assert replay.recipe.input_checksum == result.recipe.input_checksum
