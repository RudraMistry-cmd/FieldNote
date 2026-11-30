from __future__ import annotations

import hashlib
import json
import re
from datetime import UTC, datetime
from uuid import UUID, uuid4

from app.models.analysis import AnalysisKind, AnalysisRecipe, AnalysisRequest, AnalysisResult, KnowledgeArtifact
from app.services.graph import GraphService
from app.storage.analysis import AnalysisStore


class AnalysisService:
    def __init__(self, store: AnalysisStore | None = None, graph: GraphService | None = None):
        self.store = store or AnalysisStore()
        self.graph = graph or GraphService()

    def create(self, request: AnalysisRequest) -> AnalysisResult:
        claims = {c.id: c for c in self.graph.claims(request.project_id)}
        selected = [claims[x] for x in request.claim_ids if x in claims]
        limitations: list[str] = []
        if len(selected) != len(request.claim_ids): limitations.append("Some requested claims were unavailable in this scope.")
        if any(c.status.value in {"conflicting", "unknown", "unresolved"} for c in selected): limitations.append("Conflicting or unresolved evidence is preserved; no single conclusion was selected.")
        values: dict[str, object] = {}
        if request.kind is AnalysisKind.COMPARISON:
            values["rows"] = [{"claim": c.text, "status": c.status.value, "confidence": c.confidence} for c in selected]
            if not selected: limitations.append("No verified claims were supplied for comparison.")
        elif request.kind is AnalysisKind.RISK:
            values["risks"] = [{"description": c.text, "evidence_status": c.status.value} for c in selected]
            limitations.append("Risk severity is not inferred without explicit evidence or user criteria.")
        elif request.kind is AnalysisKind.HYPOTHESIS:
            values["hypothesis"] = request.question or request.title
            values["testable"] = bool(selected)
            if not selected: limitations.append("Insufficient verified evidence to test this hypothesis.")
        elif request.kind is AnalysisKind.SCENARIO:
            values["scenario"] = request.question or request.title
            limitations.append("This is a scenario, not a forecast or factual finding.")
        elif request.kind is AnalysisKind.TREND:
            ordered = sorted(selected, key=lambda c: c.recorded_at)
            values["observations"] = [{"recorded_at": c.recorded_at.isoformat(), "claim": c.text} for c in ordered]
            if len(ordered) < 2: limitations.append("At least two dated claims are needed for a trend.")
        else:
            values["claims"] = [c.text for c in selected]
        ids = [c.id for c in selected]
        digest = hashlib.sha256(json.dumps({"kind": request.kind.value, "title": request.title, "claims": [str(x) for x in ids], "dimensions": request.dimensions, "assumptions": request.assumptions}, sort_keys=True).encode()).hexdigest()
        recipe = AnalysisRecipe(id=uuid4(), analysis_id=uuid4(), operation=request.kind.value, parameters={"dimensions": ",".join(request.dimensions)}, input_revision_ids=ids, input_checksum=digest)
        result = AnalysisResult(id=recipe.analysis_id, kind=request.kind, title=request.title, project_id=request.project_id, values=values, citations=ids, limitations=limitations, assumptions=request.assumptions, recipe=recipe, created_at=datetime.now(UTC))
        return self.store.save(result)

    def replay(self, analysis_id: UUID, project_id: UUID | None = None) -> AnalysisResult:
        existing = self.store.get(analysis_id, project_id)
        if existing is None: raise KeyError("Analysis not found.")
        dimensions = [x for x in str(existing.recipe.parameters.get("dimensions", "")).split(",") if x]
        request = AnalysisRequest(kind=existing.kind, title=existing.title, project_id=existing.project_id, claim_ids=existing.recipe.input_revision_ids, assumptions=existing.assumptions, dimensions=dimensions)
        replayed = self.create(request)
        if replayed.recipe.input_checksum != existing.recipe.input_checksum: raise ValueError("Input checksum changed; analysis is not reproducible.")
        return replayed

    def artifact(self, analysis: AnalysisResult, artifact_type: str = "markdown") -> KnowledgeArtifact:
        lines = [f"# {analysis.title}", "", f"Analysis type: {analysis.kind.value}", ""]
        if analysis.values.get("rows"):
            lines += ["| Claim | Status | Confidence |", "|---|---|---|"]
            lines += [f"| {r['claim']} | {r['status']} | {r['confidence']:.2f} |" for r in analysis.values["rows"]]
        else: lines += [str(analysis.values)]
        if analysis.limitations: lines += ["", "## Limitations", *[f"- {x}" for x in analysis.limitations]]
        return self.store.save_artifact(KnowledgeArtifact(id=uuid4(), project_id=analysis.project_id, title=analysis.title, artifact_type=artifact_type, content="\n".join(lines), source_claim_ids=analysis.citations, limitations=analysis.limitations))
