"""Comparison citations must contain only the checked, attributable source span."""

from app.coverage import material_facets
from app.facet_refinement import refine_comparison_packet
from app.models.source import Source
from app.models.synthesis import EvidencePacket, EvidencePassage, PacketClaim
from app.semantic_facets import verify_packet_facets
from app.synthesis import synthesize
from app.models.research import ResearchRequest


class NoEdges:
    def generate(self, request):
        from app.llm import ModelResponse
        return ModelResponse(provider="test", model="test", finish_reason="stop", text='{"supports":[]}')


def _packet(source, excerpt):
    return EvidencePacket(claims=(PacketClaim(
        id="claim-1", text=excerpt, status="verified",
        passages=(EvidencePassage(source_id=source.source_id, title=source.title,
                                  url=source.url, excerpt=excerpt),),
    ),))


def test_flattened_table_is_removed_from_verified_comparison_finding_and_citation():
    excerpt = ("Operational cost $0 $0 (self-managed) $50-200/mo\n\n"
               "Backup complexity Litestream (configure once) pg_dump / WAL-E Provider-managed\n\n"
               "SQLite wins on reads because there’s no protocol overhead. It’s a function call into the same "
               "process. PostgreSQL wins on concurrent write throughput, which matters at scale but rarely at launch.")
    source = Source(url="https://example.org/sqlite-postgresql", title="SQLite versus PostgreSQL",
                    source_id="source-1", extracted_text=excerpt)
    facets = material_facets("Compare SQLite and PostgreSQL for concurrent write handling and operational "
                             "overhead. Address both databases for both criteria.", [])
    original = _packet(source, excerpt)
    spans = {}
    support, error = verify_packet_facets(facets, original, [source], NoEdges(), support_spans=spans)
    assert error is None
    refined, mapped, origins = refine_comparison_packet(facets, original, [source], support, spans)
    assert [facet.label for facet in facets if facet.id in mapped] == ["PostgreSQL — concurrent write handling"]
    assert len(refined.claims) == 1
    claim = refined.claims[0]
    assert claim.text == "PostgreSQL wins on concurrent write throughput, which matters at scale but rarely at launch."
    assert claim.passages[0].excerpt == claim.text
    assert claim.text in source.extracted_text
    assert claim.passages[0].source_id == source.source_id
    assert claim.passages[0].url == source.url
    assert origins == {claim.id: "claim-1"}
    assert mapped == {facets[1].id: frozenset({f"{claim.id}:1"})}
    outcome = synthesize(ResearchRequest(question="Compare SQLite and PostgreSQL for concurrent writes."),
                         refined, NoEdges(), can_call_model=lambda: False,
                         facet_claims=[(facets[1].label, frozenset({claim.id}))])
    assert "Operational cost" not in outcome.answer
    assert "Backup complexity" not in outcome.answer
    assert outcome.record.citations[0].excerpt == claim.text


def test_refinement_rejects_swapped_subject_table_only_and_heading_only_edges():
    facets = material_facets("Compare Alder and Beech for compression and operational cost.", [])
    for excerpt, subject, predicate in (
        ("Beech supports compression.", "Alder", "supports compression"),
        ("Alder Beech Operational cost $0 $20 $50", "Alder", "Operational cost $0 $20 $50"),
        ("Alder compression\n\nBeech features", "Alder", "compression"),
    ):
        source = Source(url="https://example.org/compare", title="Alder and Beech",
                        source_id="source-1", extracted_text=excerpt)
        original = _packet(source, excerpt)
        facet = next(item for item in facets if item.subject == subject and
                     item.criterion == "compression")
        refined, mapping, origins = refine_comparison_packet(
            facets, original, [source], {facet.id: frozenset({"claim-1:1"})},
            {(facet.id, "claim-1:1"): predicate},
        )
        assert refined.claims == ()
        assert mapping == {}
        assert origins == {}


def test_refinement_rejects_changed_excerpt_and_duplicate_source_identity():
    facets = material_facets("Compare Alder and Beech for compression.", [])
    excerpt = "Alder supports compression."
    source = Source(url="https://example.org/alder", title="Alder", source_id="source-1",
                    extracted_text=excerpt)
    original = _packet(source, excerpt)
    support = {facets[0].id: frozenset({"claim-1:1"})}
    spans = {(facets[0].id, "claim-1:1"): "supports compression"}
    changed = source.model_copy(update={"extracted_text": "Alder supports transparency."})
    duplicate = source.model_copy(update={"url": "https://example.org/other"})
    assert not refine_comparison_packet(facets, original, [changed], support, spans)[0].claims
    assert not refine_comparison_packet(facets, original, [source, duplicate], support, spans)[0].claims
