from pathlib import Path
from uuid import uuid4

from app.models.analysis import AnalysisKind, AnalysisRequest
from app.models.graph import Claim, ClaimStatus
from app.services.analysis import AnalysisService
from app.services.graph import GraphService
from app.storage.analysis import AnalysisStore
from app.storage.graph import GraphStore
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
