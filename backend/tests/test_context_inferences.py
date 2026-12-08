"""Joined source reasoning stays explicitly labeled as inference."""

from app.coverage import assess_coverage, material_facets, passage_relevant
from app.evidence import assess_findings
from app.evidence_packet import build_evidence_packet
from app.models.findings import Finding
from app.models.research import ResearchRequest
from app.models.source import Source, SourceReference
from app.synthesis import synthesize


QUESTION = (
    "How do Python asyncio.create_task and asyncio.to_thread propagate context variables, "
    "and what happens when code inside each changes a context variable?"
)
TASK_PASSAGE = (
    "asyncio.create_task(coro, *, context=None) wraps the coroutine in a Task. "
    "The current context copy is created when no context is provided."
)
THREAD_PASSAGE = (
    "asyncio.to_thread(func, *args, **kwargs) runs the function in a separate thread "
    "and propagates the current contextvars.Context."
)
CONTEXT_PASSAGE = (
    "Any changes that the main function makes to var will be contained in ctx. "
    "However, outside of ctx, var is still set to spam.\n\n"
    "Each thread has its own effective stack of Context objects. The current context is the Context object "
    "at the top of the current thread's stack. Any changes to ContextVar values via the ContextVar.set() "
    "method are recorded in the current context."
)


def _fixture(question=QUESTION):
    sources = [
        Source(
            url="https://docs.python.org/3/library/asyncio-task.html", source_id="task",
            title="Coroutines and tasks", extracted_text=TASK_PASSAGE,
        ),
        Source(
            url="https://docs.python.org/3/library/asyncio-task.html#asyncio.to_thread", source_id="thread",
            title="Coroutines and tasks", extracted_text=THREAD_PASSAGE,
        ),
        Source(
            url="https://docs.python.org/3/library/contextvars.html", source_id="context",
            title="contextvars — Context Variables", extracted_text=CONTEXT_PASSAGE,
        ),
    ]
    findings = [
        Finding(text=TASK_PASSAGE, excerpt=TASK_PASSAGE,
                sources=[SourceReference(url=sources[0].url, source_id="task")]),
        Finding(text=THREAD_PASSAGE, excerpt=THREAD_PASSAGE,
                sources=[SourceReference(url=sources[1].url, source_id="thread")]),
    ]
    facets = material_facets(question, [])
    evidence = assess_findings(findings, sources, request=ResearchRequest(question=question), facets=facets)
    return sources, facets, evidence


def test_url_prefixed_numbered_contextvar_question_uses_joined_source_inference():
    question = (
        "Using the official Python docs at https://docs.python.org/3/library/asyncio-task.html "
        "and https://docs.python.org/3/library/asyncio-task.html#asyncio.to_thread, "
        "compare asyncio.create_task and asyncio.to_thread: "
        "(1) which Context is copied or propagated when scheduled, and "
        "(2) does rebinding a ContextVar inside the task or thread change the caller's value "
        "after it completes? Cite exact source passages for both APIs."
    )
    sources, facets, evidence = _fixture(question)

    packet = build_evidence_packet(evidence, sources, question, facets=facets)

    inferred = [claim for claim in packet.claims if claim.status.value == "inferred"]
    assert len(inferred) == 2
    assert {claim.facet_ids[0] for claim in inferred} == {facets[2].id, facets[3].id}
    outcome = synthesize(ResearchRequest(question=question), packet, None, can_call_model=lambda: False)
    coverage = assess_coverage(facets, evidence, outcome.record, sources)
    assert [item.status for item in coverage] == ["supported"] * 4
    assert [item.support_basis for item in coverage] == ["direct", "direct", "inferred", "inferred"]


def test_context_write_outcomes_are_joined_and_marked_as_inference():
    sources, facets, evidence = _fixture()
    packet = build_evidence_packet(evidence, sources, QUESTION, facets=facets)
    inferred = [claim for claim in packet.claims if claim.status.value == "inferred"]
    assert len(inferred) == 2
    assert all(item.status.value != "inferred" for item in evidence.assessments)
    assert {claim.facet_ids[0] for claim in inferred} == {facets[2].id, facets[3].id}
    for claim in inferred:
        assert claim.text.startswith("Supported inference:")
        assert len(claim.passages) == (2 if claim.facet_ids == (facets[2].id,) else 3)
        assert all(passage.excerpt in next(source.extracted_text for source in sources
                                           if source.url == passage.url) for passage in claim.passages)

    by_url = {source.url: source for source in sources}
    facet_claims = [(facet.label, frozenset(
        claim.id for claim in packet.claims if facet.id in claim.facet_ids or any(
            passage_relevant(facet, passage.excerpt, by_url[passage.url])
            for passage in claim.passages if passage.url in by_url
        )
    )) for facet in facets]
    outcome = synthesize(ResearchRequest(question=QUESTION), packet, None,
                         can_call_model=lambda: False, facet_claims=facet_claims)
    coverage = assess_coverage(facets, evidence, outcome.record, sources)
    assert [item.status for item in coverage] == ["supported"] * 4
    assert [item.support_basis for item in coverage] == ["direct", "direct", "inferred", "inferred"]
    assert all(item.citation_numbers for item in coverage)
    assert "inferences combined from separately cited source passages" in outcome.answer
    assert outcome.answer.count("Supported inference:") == 2


def test_inference_requires_official_semantics_and_direct_api_premise():
    sources, facets, evidence = _fixture()
    without_semantics = build_evidence_packet(evidence, sources[:2], QUESTION, facets=facets)
    assert not any(claim.status.value == "inferred" for claim in without_semantics.claims)

    unrelated = sources[2].model_copy(update={"url": "https://example.org/contextvars.html"})
    without_official_source = build_evidence_packet(evidence, [*sources[:2], unrelated], QUESTION, facets=facets)
    assert not any(claim.status.value == "inferred" for claim in without_official_source.claims)

    unsupported = evidence.model_copy(update={
        "assessments": [evidence.assessments[0].model_copy(update={"direct_support": False}),
                        *evidence.assessments[1:]],
    })
    without_direct_api_premise = build_evidence_packet(unsupported, sources, QUESTION, facets=facets)
    assert not any(claim.facet_ids == (facets[2].id,) for claim in without_direct_api_premise.claims)


def test_generic_context_mentions_and_other_apis_do_not_create_inferences():
    sources, facets, evidence = _fixture()
    generic = sources[2].model_copy(update={
        "extracted_text": "Context variables store values in the current context.",
    })
    no_isolation_rule = build_evidence_packet(evidence, [*sources[:2], generic], QUESTION, facets=facets)
    assert not any(claim.status.value == "inferred" for claim in no_isolation_rule.claims)

    other_api_facets = [facet.model_copy(update={"subject": "asyncio.create_subprocess_exec"}) for facet in facets]
    other_api = build_evidence_packet(evidence, sources, QUESTION, facets=other_api_facets)
    assert not any(claim.status.value == "inferred" for claim in other_api.claims)


def test_direct_mutation_support_keeps_its_direct_status():
    sources, facets, evidence = _fixture()
    direct = (
        "asyncio.to_thread() copies the current context into a worker thread. "
        "Calling ContextVar.set() there changes the worker's value; the caller's value is unaffected."
    )
    sources[1] = sources[1].model_copy(update={"extracted_text": direct})
    findings = [Finding(text=direct, excerpt=direct,
                        sources=[SourceReference(url=sources[1].url, source_id="thread")])]
    evidence = assess_findings(findings, sources, request=ResearchRequest(question=QUESTION), facets=facets)
    packet = build_evidence_packet(evidence, sources, QUESTION, facets=facets)
    assert any(claim.status.value == "verified" and direct in claim.text for claim in packet.claims)
    assert not any(claim.facet_ids == (facets[3].id,) for claim in packet.claims)
