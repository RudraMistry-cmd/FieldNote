from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from uuid import UUID, uuid4

from app.models.analysis import AnalysisInputs, AnalysisKind, AnalysisRecipe, AnalysisRequest, AnalysisResult, KnowledgeArtifact, PinnedAnalysisClaim
from app.services.graph import GraphService
from app.storage.analysis import AnalysisStore


class AnalysisService:
    def __init__(self, store: AnalysisStore | None = None, graph: GraphService | None = None):
        self.store = store or AnalysisStore()
        self.graph = graph or GraphService()

    def create(self, request: AnalysisRequest) -> AnalysisResult:
        claims = {c.id: c for c in self.graph.claims(request.project_id)}
        pinned = []
        for key in request.claim_ids:
            claim = claims.get(key)
            if claim is None:
                continue
            revision = next((item for item in self.graph.revisions(key) if item.revision == claim.revision), None)
            if revision is None:
                continue
            edges = tuple(sorted(self.graph.edges(key), key=lambda edge: str(edge.id)))
            current = self.graph.claim(key)
            if current is None or current.revision != claim.revision:
                raise ValueError("An input claim changed while it was being pinned. Retry the analysis.")
            pinned.append(PinnedAnalysisClaim(revision=revision, evidence=edges))
        return self.store.save(self._calculate(AnalysisInputs(request=request, claims=tuple(pinned))))

    @staticmethod
    def _checksum(inputs: AnalysisInputs, version: str) -> str:
        payload = {"calculation_version": version, "inputs": inputs.model_dump(mode="json")}
        encoded = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        return hashlib.sha256(encoded.encode("utf-8")).hexdigest()

    def _calculate(self, inputs: AnalysisInputs) -> AnalysisResult:
        request = inputs.request
        selected = [item.revision for item in inputs.claims]
        limitations: list[str] = []
        if len(selected) != len(request.claim_ids): limitations.append("Some requested claims were unavailable in this scope.")
        if any(c.status.value in {"conflicting", "unknown", "unresolved"} for c in selected): limitations.append("Conflicting or unresolved evidence is preserved; no single conclusion was selected.")
        values: dict[str, object] = {}
        if request.kind is AnalysisKind.COMPARISON:
            values["rows"] = [{"claim": c.text, "status": c.status.value, "confidence": c.confidence} for c in selected]
            limitations.append("Lays out retained claims. It does not calculate comparative performance.")
            if not selected: limitations.append("No verified claims were supplied for comparison.")
        elif request.kind is AnalysisKind.RISK:
            values["risks"] = [{"description": c.text, "evidence_status": c.status.value} for c in selected]
            limitations.append("Risk severity is not inferred without explicit evidence or user criteria.")
        elif request.kind is AnalysisKind.HYPOTHESIS:
            values["hypothesis"] = request.question or request.title
            values["testable"] = False
            values["evaluation_status"] = "not_evaluated"
            values["evidence_count"] = len(selected)
            limitations.append("This operation collects evidence references. Hypothesis testability and results have not been evaluated.")
        elif request.kind is AnalysisKind.SCENARIO:
            values["scenario"] = request.question or request.title
            limitations.append("This is a scenario, not a forecast or factual finding.")
        elif request.kind is AnalysisKind.TREND:
            ordered = sorted(selected, key=lambda c: c.recorded_at)
            values["observations"] = [{"recorded_at": c.recorded_at.isoformat(), "claim": c.text} for c in ordered]
            if len(ordered) < 2: limitations.append("At least two dated claims are needed for a trend.")
            limitations.append("Orders observations by date. No statistical trend was estimated.")
        else:
            values["claims"] = [c.text for c in selected]
        ids = [c.claim_id for c in selected]
        recipe = AnalysisRecipe(
            id=uuid4(), analysis_id=uuid4(), operation=request.kind.value,
            parameters={"question": request.question}, input_revision_ids=[claim.id for claim in selected],
            calculation_version="2", inputs=inputs, input_checksum=self._checksum(inputs, "2"),
        )
        return AnalysisResult(id=recipe.analysis_id, kind=request.kind, title=request.title, project_id=request.project_id,
                              values=values, citations=ids, limitations=limitations, assumptions=request.assumptions,
                              recipe=recipe, status="partial" if len(selected) != len(request.claim_ids) else "completed",
                              created_at=datetime.now(UTC))

    def replay(self, analysis_id: UUID, project_id: UUID | None = None) -> AnalysisResult:
        existing = self.store.get(analysis_id, project_id)
        if existing is None: raise KeyError("Analysis not found.")
        recipe = existing.recipe
        inputs = recipe.inputs
        if inputs is None or recipe.calculation_version != "2":
            raise ValueError("The pinned inputs or calculation version are unavailable for this analysis.")
        request = inputs.request
        if (request.project_id != project_id or request.kind != existing.kind or request.title != existing.title
                or request.assumptions != existing.assumptions or recipe.operation != request.kind.value
                or recipe.parameters != {"question": request.question}
                or recipe.input_revision_ids != [item.revision.id for item in inputs.claims]
                or any(edge.project_id != project_id or edge.claim_id != item.revision.claim_id
                       for item in inputs.claims for edge in item.evidence)
                or self._checksum(inputs, recipe.calculation_version) != recipe.input_checksum):
            raise ValueError("The pinned analysis inputs changed or failed scope validation.")
        if [item.revision.claim_id for item in inputs.claims] != request.claim_ids:
            raise ValueError("Some requested analysis inputs were unavailable when the result was created.")
        replayed = self._calculate(inputs)
        if replayed.values != existing.values or replayed.citations != existing.citations:
            raise ValueError("The pinned inputs could not reproduce the saved analysis result.")
        return self.store.save(replayed)

    def artifact(self, analysis: AnalysisResult, artifact_type: str = "markdown") -> KnowledgeArtifact:
        lines = [f"# {analysis.title}", "", f"Analysis type: {analysis.kind.value}", ""]
        if analysis.values.get("rows"):
            lines += ["| Claim | Status | Confidence |", "|---|---|---|"]
            lines += [f"| {r['claim']} | {r['status']} | {r['confidence']:.2f} |" for r in analysis.values["rows"]]
        else: lines += [str(analysis.values)]
        if analysis.limitations: lines += ["", "## Limitations", *[f"- {x}" for x in analysis.limitations]]
        return self.store.save_artifact(KnowledgeArtifact(id=uuid4(), project_id=analysis.project_id, title=analysis.title, artifact_type=artifact_type, content="\n".join(lines), source_claim_ids=analysis.citations, limitations=analysis.limitations))
