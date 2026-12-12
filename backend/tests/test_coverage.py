from app.coverage import (assess_coverage, declared_list_entries, document_sections,
                          explicit_source_only_request, material_facets,
                          passage_relevant, requested_numbered_items)
from app.models.evidence import EvidenceReport
from app.models.source import Source, SourcePage
from app.models.synthesis import EvidencePacket, ResolvedCitation, SynthesisRecord
from app.evidence import _candidate_passages
from app.web.extract import extract_html

from datetime import UTC, datetime
import httpx2
import pytest


@pytest.mark.parametrize("question,subjects,criteria", [
    ("Compare SQLite and PostgreSQL for concurrent write handling and operational overhead. "
     "Address both databases for both criteria.", ("SQLite", "PostgreSQL"),
     ("concurrent write handling", "operational overhead")),
    ("Compare SQLite vs PostgreSQL on concurrent writes and operational overhead; cover each for both.",
     ("SQLite", "PostgreSQL"), ("concurrent writes", "operational overhead")),
    ("Compare PostgreSQL and SQLite for concurrent writes and operational overhead? "
     "Cover both subjects for all dimensions.", ("PostgreSQL", "SQLite"),
     ("concurrent writes", "operational overhead")),
    ("Compare SQLite and PostgreSQL for concurrent writes and operational overhead, "
     "address both systems for each criterion.", ("SQLite", "PostgreSQL"),
     ("concurrent writes", "operational overhead")),
    ("Compare SQLite and PostgreSQL for concurrent writes and operational overhead and "
     "address both subjects for all criteria.", ("SQLite", "PostgreSQL"),
     ("concurrent writes", "operational overhead")),
])
def test_comparison_scope_clauses_do_not_become_dimensions(question, subjects, criteria):
    facets = material_facets(question, [])
    assert [(facet.subject, facet.criterion) for facet in facets] == [
        (subject, criterion) for criterion in criteria for subject in subjects
    ]
    assert all("address both" not in facet.label.casefold() and "cover both" not in facet.label.casefold()
               for facet in facets)


def test_comparison_preserves_both_criteria_as_actual_research_content():
    question = "Compare Clause A and Clause B for how they address both criteria in the statute."
    facets = material_facets(question, [])
    assert len(facets) == 2
    assert all(facet.criterion == "how they address both criteria in the statute" for facet in facets)


@pytest.mark.parametrize(("instruction", "second_question", "second_dimension"), [
    ("Address each API separately", "If code inside either execution context changes a variable, does it change the caller's value?",
     "changes a context variable"),
    ("Cover both APIs separately", "Which API runs on a separate thread?", "Which API runs on a separate thread"),
    ("Discuss each API individually", "Does each preserve cancellation behavior?",
     "Does each preserve cancellation behavior"),
])
def test_separate_api_instructions_decompose_each_dimension_without_replacing_it(
        instruction, second_question, second_dimension):
    question = ("How do Python asyncio.create_task and asyncio.to_thread propagate context variables? "
                f"{second_question} {instruction}.")
    facets = material_facets(question, [])
    assert [(facet.subject, facet.criterion) for facet in facets] == [
        ("asyncio.create_task", "propagate context variables"),
        ("asyncio.to_thread", "propagate context variables"),
        ("asyncio.create_task", second_dimension),
        ("asyncio.to_thread", second_dimension),
    ]
    assert all(instruction.casefold() not in facet.label.casefold() for facet in facets)


def test_single_api_question_separates_operation_and_context_propagation():
    question = ("What does Python asyncio.to_thread do, and does it propagate the current "
                "contextvars.Context to the worker thread?")
    facets = material_facets(question, [])
    assert [(facet.subject, facet.criterion) for facet in facets] == [
        ("asyncio.to_thread", "operation and purpose"),
        ("asyncio.to_thread", "propagate the current contextvars.Context to the worker thread"),
    ]
    source = Source(
        url="https://docs.python.org/3/library/asyncio-task.html#asyncio.to_thread",
        title="Coroutines and Tasks", source_id="asyncio-task",
        extracted_text=("asyncio.to_thread(func, /, *args, **kwargs)\n\n"
                        "Asynchronously run function func in a separate thread.\n\n"
                        "Also, the current contextvars.Context is propagated, allowing context variables "
                        "from the event loop thread to be accessed in the separate thread."),
    )
    passages = source.extracted_text.split("\n\n")
    operation, propagation = "\n\n".join(passages[:2]), passages[2]
    assert passage_relevant(facets[0], operation, source)
    assert passage_relevant(facets[1], propagation, source)
    assert not passage_relevant(facets[0], "asyncio.to_thread is an API.", source)


def test_comparison_requires_both_subjects_on_both_dimensions():
    facets = material_facets("Compare Engine A and Engine B for concurrent writes and operational overhead.", [])
    source = Source(url="https://example.org/engine-a", title="Engine A", source_id="one",
                    extracted_text="Engine A serializes concurrent writes.")
    citation = ResolvedCitation(source_id="one", title=source.title, url=source.url,
                                excerpt=source.extracted_text, claim_id="claim-1", number=1)
    record = SynthesisRecord(packet=EvidencePacket(), citations=(citation,), mode="deterministic_evidence")
    assert len(facets) == 4
    assert [item.status for item in assess_coverage(facets, EvidenceReport(), record, [source])] == [
        "supported", "unanswered", "unanswered", "unanswered",
    ]


def test_simple_acronym_definition_requires_the_definition_not_a_heading_or_property():
    question = "What is RAM?"
    facet = material_facets(question, [])[0]
    definition = ("RAM (Random Access Memory) is fast, volatile semiconductor memory the CPU uses "
                  "to hold programs and data while they are actively running; it is wiped the moment you switch the device off.")
    heading = "ROM: Read-only memory RAM - UMBC CSEE."
    comparison_intro = "The differences between ROM (Read Only Memory) and RAM (Random Access Memory) are:"
    property_only = "RAM, on the other hand, is considered a volatile memory, only holding data while the computer runs."
    source = Source(url="https://example.org/memory", source_id="memory", title="RAM and ROM",
                    extracted_text="\n\n".join((heading, comparison_intro, property_only, definition)))
    candidates = _candidate_passages(question, [source], facets=[facet])
    assert any(item.text == definition and facet.id in item.facet_ids for item in candidates.values())
    for bad in (heading, comparison_intro, property_only,
                "ROM is read-only memory; RAM is mentioned in this article about memory.",
                "RAM is discussed here alongside volatile storage and ROM.",
                "RAM (Random Access Memory) is one of the most important components inside your computer, yet many people do not understand it.",
                "RAM (Read Only Memory) is a type of memory that stores programs for a computer."):
        assert not passage_relevant(facet, bad, source)
    assert passage_relevant(facet, definition, source)

    def coverage(excerpt):
        citation = ResolvedCitation(source_id="memory", title=source.title, url=source.url,
                                    excerpt=excerpt, claim_id="claim-1", number=1)
        record = SynthesisRecord(packet=EvidencePacket(), citations=(citation,), mode="deterministic_evidence")
        return assess_coverage([facet], EvidenceReport(), record, [source])[0].status

    assert coverage(heading) == "unanswered"
    assert coverage(definition) == "supported"


def test_exact_pdf_excerpt_from_wrong_section_and_wrong_version_do_not_cover_question():
    question = "What does section 9 say about concurrent writes in version 3.2?"
    facet = material_facets(question, [])[0]
    wrong = "Concurrent writes use a single writer and opt-in waiting."
    correct = "Concurrent writes use separate queues and a bounded wait."
    source = Source(url="https://example.org/manual.pdf", title="Manual version 3.2",
                    content_type="application/pdf", extracted_text=f"Section 2 Setup\n{wrong}\nSection 9 Concurrency\n{correct}")
    assert not passage_relevant(facet, wrong, source)
    assert passage_relevant(facet, correct, source)
    assert not passage_relevant(facet, "Section 9 Concurrency", source)
    assert not passage_relevant(facet, correct, source.model_copy(update={"title": "Manual version 2.5"}))


def test_numbered_request_requires_item_coverage():
    facets = material_facets("List three isolation levels in the manual.", [])
    assert facets[-1].item_count == 3
    assert facets[-1].status == "unanswered"


def test_pdf_definition_and_page_instruction_does_not_become_a_research_facet():
    question = (
        "What is cloud computing according to NIST SP 800-145? Give the exact definition and "
        "cite the physical PDF page. Use "
        "https://nvlpubs.nist.gov/nistpubs/Legacy/SP/nistspecialpublication800-145.pdf"
    )

    facets = material_facets(question, [])

    assert len(facets) == 2
    assert "cloud computing" in facets[0].criterion.lower()
    assert "give the exact definition" not in facets[0].criterion.lower()
    assert facets[1].requires_page is True
    assert facets[1].requires_pdf is True


def test_authority_qualified_pdf_definition_matches_its_exact_page_passage():
    question = "What is cloud computing according to NIST SP 800-145? Cite the physical PDF page."
    facets = material_facets(question, [])
    excerpt = (
        "Cloud computing is a model for enabling ubiquitous, convenient, on-demand network access "
        "to a shared pool of configurable computing resources that can be rapidly provisioned and "
        "released with minimal management effort or service provider interaction."
    )
    source = Source(
        url="https://nvlpubs.nist.gov/nistpubs/Legacy/SP/nistspecialpublication800-145.pdf",
        title="NIST SP 800-145, The NIST Definition of Cloud Computing",
        extracted_text=excerpt,
        pages=[SourcePage(page_number=6, text=excerpt)],
    )

    assert len(facets) == 2
    assert passage_relevant(facets[0], excerpt, source)
    assert passage_relevant(facets[1], excerpt, source)
    pdf_wrapped_definition = (
        "Cloud computing is a model for enabling ubiquitous, convenient, on- demand network access to a shared "
        "pool of configurable computing resources (e.g., networks, servers, storage, applications, and services) "
        "that can be rapidly provisioned and released with minimal management effort or service provider interaction."
    )
    assert passage_relevant(facets[0], pdf_wrapped_definition, source)
    mirror_intro = "Cloud computing is a relatively new business model in the computing world."
    mirror = Source(
        url="https://profsandhu.com/cs6393_s13/nist-SP800-145.pdf",
        title="NIST SP 800-145, The NIST Definition of Cloud Computing",
        source_id="nist-mirror", content_type="application/pdf",
        extracted_text=mirror_intro,
        pages=[SourcePage(page_number=3, text=mirror_intro)],
    )
    assert not passage_relevant(facets[0], mirror_intro, mirror)
    exact_definition_mirror = mirror.model_copy(update={
        "extracted_text": excerpt,
        "pages": [SourcePage(page_number=6, text=excerpt)],
    })
    assert not passage_relevant(facets[0], excerpt, exact_definition_mirror)
    exact_mirror_citation = ResolvedCitation(
        source_id=exact_definition_mirror.source_id,
        title=exact_definition_mirror.title,
        url=exact_definition_mirror.url,
        excerpt=excerpt,
        claim_id="claim-mirror-definition",
        number=2,
        locator="page 6",
    )
    exact_mirror_record = SynthesisRecord(
        packet=EvidencePacket(), citations=(exact_mirror_citation,), mode="deterministic_evidence"
    )
    assert assess_coverage(
        facets[:1], EvidenceReport(), exact_mirror_record, [exact_definition_mirror]
    )[0].status == "unanswered"

    weak_citation = ResolvedCitation(source_id=mirror.source_id, title=mirror.title, url=mirror.url,
                                    excerpt=mirror_intro, claim_id="claim-weak", number=1, locator="page 3")
    weak_record = SynthesisRecord(packet=EvidencePacket(), citations=(weak_citation,), mode="deterministic_evidence")
    assert assess_coverage(facets[:1], EvidenceReport(), weak_record, [mirror])[0].status == "unanswered"


def test_declared_labeled_pdf_list_requires_all_items_and_physical_pages():
    question = ("What five essential characteristics of cloud computing does NIST define? "
                "Give exact definitions and the physical page from https://example.org/cloud.pdf")
    facets = material_facets(question, [])
    assert len(facets) == 2
    assert facets[0].item_count == facets[1].item_count == 5
    assert facets[1].requires_page
    assert all("physical page from" not in facet.criterion for facet in facets)
    page = SourcePage(page_number=6, text=(
        "This cloud model is composed of five essential characteristics, three service models, and four deployment models.\n"
        "Essential Characteristics:\n"
        "On-demand self-service. A consumer can automatically provision computing capabilities without provider interaction.\n"
        "Broad network access. Capabilities are available over the network using standard client mechanisms.\n"
        "Resource pooling. Provider resources serve multiple consumers using a multi-tenant model.\n"
        "Rapid elasticity. Capabilities can be provisioned and released to scale with demand.\n"
        "Measured service. Cloud systems meter and optimize resource use and report consumption.\n"
    ))
    source = Source(url="https://example.org/cloud.pdf", title="Cloud computing definition",
                    source_id="cloud", content_type="application/pdf", extracted_text=page.text, pages=[page])
    entries = declared_list_entries(facets[0], source)
    assert [label for label, _ in entries] == ["On-demand self-service", "Broad network access",
                                               "Resource pooling", "Rapid elasticity", "Measured service"]
    assert all(passage_relevant(facet, excerpt, source) for facet in facets for _, excerpt in entries)

    citations = tuple(ResolvedCitation(source_id="cloud", title=source.title, url=source.url,
                                       excerpt=excerpt, claim_id=f"claim-{index}", number=index,
                                       locator="page 6")
                      for index, (_, excerpt) in enumerate(entries, 1))
    complete = SynthesisRecord(packet=EvidencePacket(), citations=citations, mode="deterministic_evidence")
    assert [facet.status for facet in assess_coverage(facets, EvidenceReport(), complete, [source])] == [
        "supported", "supported",
    ]
    incomplete = complete.model_copy(update={"citations": citations[:-1]})
    assert [facet.status for facet in assess_coverage(facets, EvidenceReport(), incomplete, [source])] == [
        "unanswered", "unanswered",
    ]


def test_authority_qualified_multi_part_pdf_question_requires_exact_definition_and_all_list_items():
    question = (
        "According to NIST SP 800-145, what is cloud computing and what are its five essential "
        "characteristics? Cite the specification and give the page number."
    )
    facets = material_facets(question, [])
    assert len(facets) == 3
    definition, characteristics, page = facets
    assert definition.item_count is None
    assert characteristics.item_count == page.item_count == 5
    assert all(facet.source_hint == "NIST SP 800-145" for facet in facets)
    assert all(facet.source_hint == "NIST SP 800-145" for facet in material_facets(
        "What is cloud computing? Give the physical page number.", [], "NIST SP 800-145",
    ))
    with_url = material_facets(
        "According to NIST SP 800-145 "
        "(https://nvlpubs.nist.gov/nistpubs/Legacy/SP/nistspecialpublication800-145.pdf), "
        "what is cloud computing and what are its five essential characteristics? "
        "Cite the specification and give the physical PDF page number.", [],
    )
    assert len(with_url) == len(facets)
    assert with_url[0].criterion == definition.criterion
    assert "(" not in with_url[0].label
    assert all(facet.source_hint == "NIST SP 800-145" for facet in with_url)

    page_text = (
        "2. The NIST Definition of Cloud Computing\n"
        "Cloud computing is a model for enabling ubiquitous, convenient, on-demand network access to a shared "
        "pool of configurable computing resources that can be rapidly provisioned and released with minimal "
        "management effort or service provider interaction.\n"
        "This cloud model is composed of five essential characteristics, three service models, and four deployment models.\n"
        "Essential Characteristics:\n"
        "On-demand self-service. A consumer can unilaterally provision computing capabilities without human interaction.\n"
        "Broad network access. Capabilities are available over the network through standard mechanisms.\n"
        "Resource pooling. Provider resources serve multiple consumers using a multi-tenant model.\n"
        "Rapid elasticity. Capabilities can be provisioned and released to scale with demand.\n"
        "Measured service. Cloud systems meter and optimize resource use and report consumption.\n"
    )
    official = Source(
        url="https://nvlpubs.nist.gov/nistpubs/legacy/sp/nistspecialpublication800-145.pdf",
        title="NIST SP 800-145, The NIST Definition of Cloud Computing", source_id="nist-800-145",
        content_type="application/pdf", extracted_text=page_text,
        pages=[SourcePage(page_number=6, text=page_text)],
    )
    definition_excerpt = next(line for line in page_text.splitlines() if line.startswith("Cloud computing is a model"))
    intro_excerpt = next(line for line in page_text.splitlines() if line.startswith("This cloud model"))
    assert passage_relevant(definition, definition_excerpt, official)
    assert not passage_relevant(characteristics, intro_excerpt, official)
    entries = declared_list_entries(characteristics, official)
    assert len(entries) == 5
    assert all(passage_relevant(characteristics, excerpt, official) for _, excerpt in entries)

    cited_wrong_document = "Grance, The NIST Definition of Cloud Computing, NIST SP 800-145."
    unrelated = Source(
        url="https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.500-322.pdf",
        title="Evaluation of Cloud Computing Services Based on NIST 800-145", source_id="nist-500-322",
        content_type="application/pdf", extracted_text=cited_wrong_document,
        pages=[SourcePage(page_number=27, text=cited_wrong_document)],
    )
    assert not passage_relevant(definition, cited_wrong_document, unrelated)
    assert not passage_relevant(page, cited_wrong_document, unrelated)

    false_citations = (
        ResolvedCitation(source_id=unrelated.source_id, title=unrelated.title, url=unrelated.url,
                         excerpt=cited_wrong_document, claim_id="claim-1", number=1, locator="page 27"),
        ResolvedCitation(source_id=official.source_id, title=official.title, url=official.url,
                         excerpt=intro_excerpt, claim_id="claim-2", number=2, locator="page 6"),
    )
    false_record = SynthesisRecord(packet=EvidencePacket(), citations=false_citations, mode="deterministic_evidence")
    assert [facet.status for facet in assess_coverage(facets, EvidenceReport(), false_record,
                                                     [official, unrelated])] == [
        "unanswered", "unanswered", "unanswered",
    ]


def test_explicit_source_of_record_instructions_do_not_become_research_facets():
    question = (
        "The specific URL is the source I want checked: https://www.rfc-editor.org/rfc/rfc999999.txt. "
        "Tell me its document title and publication date. If the URL returns an error or the document "
        "cannot be verified, say that clearly and do not guess."
    )

    facets = material_facets(question, [])

    assert explicit_source_only_request(question)
    assert [(facet.label, facet.criterion) for facet in facets] == [
        ("document title", "document title"),
        ("publication date", "publication date"),
    ]
    assert not explicit_source_only_request(
        question + " Also cross-check the metadata with other sources."
    )


def test_negated_search_instruction_keeps_request_source_only_and_out_of_facets():
    question = (
        "The specific URL is the source I want checked: https://docs.python.org/3/library/asyncio-task.html. "
        "According to that page, what does asyncio.to_thread do? Does it propagate the current context to the worker thread? "
        "If the URL is unavailable, say so and do not search other sources."
    )

    facets = material_facets(question, [])

    assert explicit_source_only_request(question)
    assert [facet.label for facet in facets] == [
        "asyncio.to_thread — operation and purpose",
        "asyncio.to_thread — propagate the current context to the worker thread",
    ]


def test_comma_joined_source_only_definition_list_and_page_requests_split_cleanly():
    question = (
        "The specific URL is the source I want checked: "
        "https://nvlpubs.nist.gov/nistpubs/Legacy/SP/nistspecialpublication800-145.pdf. "
        "According to NIST SP 800-145, what is cloud computing, what are its five essential characteristics, "
        "and on which physical PDF pages are the definition and list stated? "
        "If the URL is unavailable, say so and do not search other sources."
    )

    facets = material_facets(question, [])

    assert [facet.label for facet in facets] == [
        "According to NIST SP 800-145 what is cloud computing",
        "what are its five essential characteristics",
        "Physical page of the requested material",
    ]
    assert facets[1].item_count == 5
    assert facets[2].requires_page


def test_natural_contextvar_question_splits_apis_and_worker_thread_changes():
    question = (
        "How do asyncio.create_task and asyncio.to_thread propagate contextvars.Context, "
        "and if code in the worker thread changes a ContextVar value, does that change "
        "propagate back to the caller?"
    )

    facets = material_facets(question, [])

    assert [(facet.subject, facet.criterion) for facet in facets] == [
        ("asyncio.create_task", "copy the current context when the task is created"),
        ("asyncio.to_thread", "propagate the current context to the worker thread"),
        ("asyncio.to_thread",
         "whether changes to a ContextVar value in the worker thread propagate back to the caller"),
    ]


def test_list_definition_entries_require_a_matching_declared_count():
    question = "List three operating modes."
    facet = material_facets(question, [])[-1]
    text = "Modes include: First mode. It operates using this documented process. Second mode. It uses another documented process."
    source = Source(url="https://example.org/modes.pdf", title="Operating modes", source_id="modes",
                    extracted_text=text, pages=[SourcePage(page_number=2, text=text)])
    assert not declared_list_entries(facet, source)


def test_late_document_section_beats_leading_repetitions_and_site_chrome_is_removed():
    late = "Concurrent writes have a dedicated queue with a bounded transaction wait."
    source = Source(url="https://example.org/manual.pdf", title="Database manual", source_id="manual",
                    extracted_text=("Introduction and boilerplate about the manual.\n" * 1000
                                    + "Section 9 Concurrent writes\n" + late))
    question = "What does section 9 say about concurrent writes?"
    passages = _candidate_passages(question, [source], facets=material_facets(question, []))
    assert any(item.text == late for item in passages.values())
    html = b"""<nav><a href="/nav">Concurrent writes</a></nav><main>
    <p>Original report <a href="/reports/concurrency">Concurrent writes analysis</a></p>
    <a href="/about/company">About the company</a><footer><a href="/offer">Research offer</a></footer></main>"""
    extracted = extract_html(html, httpx2.URL("https://example.org/manual"), "text/html", datetime.now(UTC), None)
    assert [str(link.url) for link in extracted.discovered_links] == ["https://example.org/reports/concurrency"]


def test_late_descriptive_article_link_survives_early_generic_link_limit():
    generic = '<p><a href="/studies/context-propagation">Read more</a></p>'
    generic += "".join(f'<p><a href="/reference/{index}">Read more</a></p>' for index in range(40))
    html = (f'<main><h1>Context propagation</h1>{generic}'
            '<p><a href="/studies/context-propagation">Original study of context propagation</a></p></main>').encode()
    source = extract_html(html, httpx2.URL("https://example.org/overview"),
                          "text/html", datetime.now(UTC), None)
    assert source is not None
    assert len(source.discovered_links) == 32
    assert str(source.discovered_links[0].url) == "https://example.org/studies/context-propagation"
    assert source.discovered_links[0].title == "Original study of context propagation"
    assert len({str(link.url) for link in source.discovered_links}) == 32


def test_extractor_excludes_cookie_and_role_navigation_text_without_losing_article_header():
    html = b"""<body>
    <div class="cookie-consent">Accept all cookies and subscribe to our newsletter.</div>
    <div role="navigation">Home Research Login</div>
    <main><header><h1>SQLite storage behavior</h1></header>
    <p>SQLite stores a database in a single file and allows one writer at a time.</p></main>
    </body>"""
    source = extract_html(html, httpx2.URL("https://example.org/sqlite"),
                          "text/html", datetime.now(UTC), None)

    assert source is not None
    assert "cookie" not in source.extracted_text.casefold()
    assert "login" not in source.extracted_text.casefold()
    assert "SQLite storage behavior" in source.extracted_text
    assert "allows one writer at a time" in source.extracted_text


def test_function_signature_grounds_the_adjacent_paragraph():
    question = "Compare api.open and api.reopen for retry behavior."
    passage = ("api.reopen(resource)\n\nResume a partially open resource.\n\n"
               "Retry behavior depends on the state of the resource.")
    source = Source(url="https://example.org/manual", title="Resource functions", source_id="manual",
                    extracted_text=passage)
    facets = material_facets(question, [])
    candidates = _candidate_passages(question, [source], facets=facets)
    assert any(item.text == passage for item in candidates.values())


def test_pdf_page_facet_requires_the_document_version_and_a_physical_locator():
    question = ("What does Guideline 9 of WCAG 1.0 say about keyboard operation? "
                "Give the physical page using https://example.org/access.pdf")
    facets = material_facets(question, [])
    excerpt = "Keyboard operation must be supported for all interactive functions."
    body = f"Guideline 9. Keyboard operation\n{excerpt}"
    source = Source(url="https://example.org/access.pdf", title="Web Guidelines 1.0", source_id="example",
                    extracted_text=body, pages=[SourcePage(page_number=12, text=body)])
    citation = ResolvedCitation(source_id="example", title=source.title, url=source.url,
                                excerpt=excerpt, claim_id="claim-1", number=1)
    record = SynthesisRecord(packet=EvidencePacket(), citations=(citation,), mode="deterministic_evidence")
    assert [f.status for f in assess_coverage(facets, EvidenceReport(), record, [source])] == ["supported", "unanswered"]
    heading = citation.model_copy(update={"locator": "page 12", "excerpt": "Guideline 9. Keyboard operation"})
    heading_record = record.model_copy(update={"citations": (heading,)})
    assert [f.status for f in assess_coverage(facets, EvidenceReport(), heading_record, [source])] == ["unanswered", "supported"]
    numbered = record.model_copy(update={"citations": (citation.model_copy(update={"locator": "page 12"}),)})
    assert [f.status for f in assess_coverage(facets, EvidenceReport(), numbered, [source])] == ["supported", "supported"]
    stale = source.model_copy(update={"title": "Web Guidelines 2.0"})
    assert all(f.status == "unanswered" for f in assess_coverage(facets, EvidenceReport(), numbered, [stale]))


def test_wrapped_requirement_is_selected_from_target_section():
    text = (
        "Section 7. External power\n"
        "7.1 Attach the red lead before attaching the black lead.\n"
        "Section 8. External controls\n"
        "8.1 Every switch must be operable using a separate\n"
        "mechanical interface during a power loss.\n"
        "Section 9. Maintenance\n"
        "9.1 Replace each switch after the annual test."
    )
    source = Source(url="https://example.org/spec.pdf", title="Service requirements", source_id="spec",
                    extracted_text=text, pages=[SourcePage(page_number=4, text=text)])
    question = ("What does section 8 require for external controls? "
                "Give the physical page using https://example.org/spec.pdf")
    facets = material_facets(question, [])
    candidates = _candidate_passages(question, [source], facets=facets)
    body = next(p for p in candidates.values() if "power loss" in p.text)
    assert body.text in text and "\nmechanical interface" in body.text
    assert facets[0].id in body.facet_ids
    assert all("red lead" not in p.text and "annual test" not in p.text for p in candidates.values())


def test_pdf_cross_reference_does_not_end_guideline_or_hide_requested_checkpoints():
    question = ("In the original WCAG 1.0 PDF, what does Guideline 9 require about device independence, "
                "and what do checkpoints 9.1 and 9.4 specifically require? Cite the substantive passages "
                "and physical pages in https://example.org/wcag.pdf")
    guideline = ("Guideline 9. Design for device-independence.\n"
                 "Use features that enable activation of page elements via a variety of input devices.\n"
                 "Refer also to guideline 1. \nGenerally, pages should allow keyboard interaction.\n"
                 "Checkpoints:\n")
    first = ("9.1 Provide client-side image maps instead of server-side image maps except where\n"
             "the regions cannot be defined with an available geometric shape.")
    fourth = "9.4 Create a logical tab order through links, form controls, and objects."
    page = guideline + first + " [Priority 1]\nTechniques for checkpoint 9.1\n" + fourth
    body = "Guideline 8. Other material.\nUnrelated material.\n" + page + "\nGuideline 10. Use interim solutions."
    source = Source(url="https://example.org/wcag.pdf", title="WCAG 1.0", source_id="wcag",
                    extracted_text=body, pages=[SourcePage(page_number=18, text=page)])
    facets = material_facets(question, [])
    assert requested_numbered_items(facets[1]) == ("9.1", "9.4")
    assert not requested_numbered_items(material_facets("What does section 9 say in version 3.2?", [])[0])
    assert first in document_sections(body, "9")[0]
    candidates = _candidate_passages(question, [source], facets=facets)
    assert any(item.text == first and facets[1].id in item.facet_ids for item in candidates.values())
    assert any(item.text == fourth and facets[1].id in item.facet_ids for item in candidates.values())
    assert not passage_relevant(facets[1], "Techniques for checkpoint 9.1", source)

    def citation(excerpt, number):
        return ResolvedCitation(source_id="wcag", title=source.title, url=source.url,
                                excerpt=excerpt, claim_id=f"claim-{number}", number=number,
                                locator="page 18")

    first_only = SynthesisRecord(packet=EvidencePacket(), mode="deterministic_evidence",
                                 citations=(citation(first, 1),))
    assert assess_coverage(facets, EvidenceReport(), first_only, [source])[1].status == "unanswered"
    both = first_only.model_copy(update={"citations": (citation(first, 1), citation(fourth, 2))})
    assert assess_coverage(facets, EvidenceReport(), both, [source])[1].status == "supported"
    wrong_page = both.model_copy(update={"citations": (citation(first, 1),
                                                        citation(fourth, 2).model_copy(update={"locator": "page 17"}))})
    assert assess_coverage(facets, EvidenceReport(), wrong_page, [source])[1].status == "unanswered"


def test_comparison_passages_are_balanced_and_do_not_misattribute_adjacent_labels():
    question = "Compare Alder and Beech for concurrent writes and operational overhead."
    sources = [
        Source(url="https://example.org/alder", title="Alder reference", source_id="alder", extracted_text=(
            "Alder only allows one writer at any instant.\n\nAlder requires no administration."
        )),
        Source(url="https://example.org/beech", title="Beech reference", source_id="beech", extracted_text=(
            "Beech requires a database server.\n\nConcurrent transactions can write to separate file blocks."
        )),
    ]
    facets = material_facets(question, [])
    candidates = _candidate_passages(question, sources, facets=facets)
    assert {fid for p in candidates.values() for fid in p.facet_ids} == {f.id for f in facets}
    assert all(p.source_id == "alder" for p in candidates.values() if facets[0].id in p.facet_ids)
    assert not passage_relevant(facets[3], "Alder requires no administration. Beech", sources[1])
