"""Two named APIs in an 'each' question need separate cited outcomes."""

from app.coverage import assess_coverage, material_facets, passage_relevant
from app.evidence import _candidate_passages, assess_findings
from app.evidence_packet import build_evidence_packet
from app.models.findings import Finding
from app.models.research import ResearchRequest
from app.models.source import Source
from app.synthesis import synthesize


QUESTION = ("How do Python asyncio.create_task and asyncio.to_thread propagate context variables, "
            "and what happens when code inside each changes a context variable?")
TASK_COPY = "If no context is provided, the Task copies the current context and later runs its coroutine in the copied context."
THREAD_COPY = "asyncio.to_thread() copies the current context into the worker thread; loop.run_in_executor() does not."
TASK_SET = "set() inside the task changes only that copy, so the parent's context is unaffected."
THREAD_SET = "to_thread copies the context into the thread; set() inside it does not come back either."


def sources():
    return [
        Source(url="https://docs.python.org/3/library/asyncio-task.html", source_id="task-doc",
               title="Coroutines and Tasks", extracted_text="asyncio.create_task()\n\n" + TASK_COPY),
        Source(url="https://example.org/thread", source_id="thread-copy", title="asyncio thread guide",
               extracted_text=THREAD_COPY),
        Source(url="https://docs.python.org/3/library/asyncio-task-change.html", source_id="task-set", title="Changes from Tasks",
               extracted_text="asyncio.create_task()\n\n" + TASK_SET),
        Source(url="https://docs.python.org/3/library/asyncio-thread-change.html", source_id="thread-set", title="asyncio thread guide",
               extracted_text=THREAD_SET),
    ]


def record(selected):
    retained = sources()
    findings = [Finding(text=excerpt, excerpt=excerpt,
                        sources=[{"url": source.url, "source_id": source.source_id}])
                for source, excerpt in zip(retained, (TASK_COPY, THREAD_COPY, TASK_SET, THREAD_SET))
                if excerpt in selected]
    facets = material_facets(QUESTION, [])
    evidence = assess_findings(findings, retained, request=ResearchRequest(question=QUESTION), facets=facets)
    packet = build_evidence_packet(evidence, retained, QUESTION, facets=facets)
    outcome = synthesize(ResearchRequest(question=QUESTION), packet, None, can_call_model=lambda: False)
    return facets, assess_coverage(facets, evidence, outcome.record, retained)


def test_each_api_and_dimension_requires_its_own_cited_passage():
    facets, full = record({TASK_COPY, THREAD_COPY, TASK_SET, THREAD_SET})
    assert [(facet.subject, facet.criterion) for facet in facets] == [
        ("asyncio.create_task", "propagate context variables"),
        ("asyncio.to_thread", "propagate context variables"),
        ("asyncio.create_task", "changes a context variable"),
        ("asyncio.to_thread", "changes a context variable"),
    ]
    assert [facet.status for facet in full] == ["supported"] * 4
    _, one_api = record({TASK_COPY, TASK_SET})
    assert [facet.status for facet in one_api] == ["supported", "unanswered", "supported", "unanswered"]


def test_retained_change_passages_are_strict_but_reset_and_wrong_api_are_not():
    facets = material_facets(QUESTION, [])
    retained = sources()
    candidates = _candidate_passages(QUESTION, retained, facets=facets)
    assert any(item.text.endswith(TASK_SET) and facets[2].id in item.facet_ids for item in candidates.values())
    assert any(item.text == THREAD_SET and facets[3].id in item.facet_ids for item in candidates.values())
    assert not passage_relevant(facets[2], THREAD_SET, retained[3])
    assert not passage_relevant(facets[3], TASK_SET, retained[2])
    reset = "Exiting a context reverts changes made while the context was entered."
    assert not passage_relevant(facets[2], reset, retained[2])
    assert not passage_relevant(facets[3], reset, retained[3])
    hint_source = Source(url="https://example.org/context#asyncio.create_task", source_id="hint",
                         title="Task context", extracted_text=reset)
    hinted = _candidate_passages(QUESTION, [hint_source], facets=facets)
    assert any(facets[2].id in item.candidate_facet_ids and facets[2].id not in item.facet_ids
               for item in hinted.values())
    mutation_question = QUESTION.replace("changes a context variable", "mutates an object stored in a context variable")
    mutation_facets = material_facets(mutation_question, [])
    assert not passage_relevant(mutation_facets[2], TASK_SET, retained[2])


def test_api_identity_does_not_scan_unrelated_page_text_for_a_subject_anchor():
    facets = material_facets(QUESTION, [])
    excerpt = "The Task copies the current context; changes remain local to the child."
    unrelated = Source(url="https://docs.python.org/3/reference/datamodel.html", source_id="unrelated",
                       title="3. Data model", extracted_text="asyncio.create_task()\n\n" + excerpt + "\n\n" + "reference " * 20_000)
    assert not passage_relevant(facets[2], excerpt, unrelated)
