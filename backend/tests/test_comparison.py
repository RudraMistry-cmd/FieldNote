import json
import pytest

from app.coverage import material_facets, passage_relevant
from app.coverage import assess_coverage
from app.evidence import _candidate_passages, evaluate_evidence
from app.evidence_packet import build_evidence_packet
from app.llm import ModelResponse
from app.models.evidence import EvidenceReport
from app.models.research import ResearchRequest
from app.models.source import Source
from app.models.synthesis import EvidencePacket, ResolvedCitation, SynthesisRecord


@pytest.mark.parametrize(("question", "title", "text", "criterion", "expected"), [
    ("Compare Python list and tuple for mutability and item access.", "Sequence types in Python",
     "Lists are mutable, whereas tuples are immutable.", "mutability", {"Python list", "tuple"}),
    ("Compare tuple and Python list regarding item access and mutability.", "Sequence types in Python",
     "Both tuples and lists support indexing to access individual elements.", "item access", {"Python list", "tuple"}),
    ("Compare PNG and JPEG for compression and transparency.", "Image formats",
     "PNG uses lossless compression, whereas JPEG uses lossy compression.", "compression", {"PNG", "JPEG"}),
    ("Compare JPEG and PNG in terms of transparency and compression.", "Image formats",
     "Unlike JPEG, PNG supports transparency through a channel.", "transparency", {"PNG"}),
    ("Compare IPv4 and IPv6 for address length and address notation.", "Internet protocols",
     "IPv4 uses a 32-bit address length; IPv6 uses a 128-bit address length.", "address length", {"IPv4", "IPv6"}),
    ("Compare CSS Grid and Flexbox for dimensions and item placement.", "CSS layout",
     "Grid provides item placement across rows and columns, while Flexbox arranges a single line of items.",
     "item placement", {"CSS Grid"}),
])
def test_comparison_predicates_have_local_owners(question, title, text, criterion, expected):
    source = Source(url="https://example.org/reference", title=title, source_id="reference", extracted_text=text)
    facets = material_facets(question, [])
    assert len(facets) == 4
    identified = {facet.subject for facet in facets if facet.criterion == criterion and passage_relevant(facet, text, source)}
    assert identified == expected


def test_use_case_scope_does_not_merge_into_comparison_dimensions():
    question = ("Compare SQLite and PostgreSQL for a small team application across "
                "concurrent writes and operational overhead. Address both databases for both criteria.")
    facets = material_facets(question, [])
    assert [(facet.subject, facet.criterion) for facet in facets] == [
        ("SQLite", "concurrent writes"), ("PostgreSQL", "concurrent writes"),
        ("SQLite", "operational overhead"), ("PostgreSQL", "operational overhead"),
    ]


def test_application_criterion_is_not_removed_as_use_case_scope():
    facets = material_facets("Compare SQLite and PostgreSQL for application performance.", [])
    assert [(facet.subject, facet.criterion) for facet in facets] == [
        ("SQLite", "application performance"), ("PostgreSQL", "application performance"),
    ]


def test_numbered_api_comparison_with_explicit_source_urls_keeps_subjects_and_criteria():
    question = (
        "Using the official Python docs at https://docs.python.org/3/library/asyncio-task.html "
        "and https://docs.python.org/3/library/asyncio-task.html#asyncio.to_thread, "
        "compare asyncio.create_task and asyncio.to_thread: "
        "(1) which Context is copied or propagated when scheduled, and "
        "(2) does rebinding a ContextVar inside the task or thread change the caller's value "
        "after it completes? Cite exact source passages for both APIs."
    )

    facets = material_facets(question, [])

    assert [(facet.subject, facet.criterion) for facet in facets] == [
        ("asyncio.create_task", "which Context is copied or propagated when scheduled"),
        ("asyncio.to_thread", "which Context is copied or propagated when scheduled"),
        ("asyncio.create_task", "does rebinding a ContextVar inside the task or thread change the caller's value after it completes"),
        ("asyncio.to_thread", "does rebinding a ContextVar inside the task or thread change the caller's value after it completes"),
    ]


def test_comparison_citation_keeps_exact_preceding_subject_context():
    question = "Compare SQLite and PostgreSQL for operational overhead."
    facet = material_facets(question, [])
    source = Source(
        url="https://example.org/what-is-sqlite", title="What Is SQLite?", source_id="ref",
        extracted_text=("PostgreSQL is a full client-server relational database. "
                        "It requires a server, connection management, and ongoing administration."),
    )
    excerpt = "It requires a server, connection management, and ongoing administration."
    evidence = EvidenceReport(assessments=[{
        "claim": "PostgreSQL requires a server, connection management, and ongoing administration.",
        "status": "verified", "sources": [{"url": source.url, "source_id": "ref"}],
        "excerpts": [excerpt], "direct_support": True, "independent_source_count": 1,
        "rationale": "Exact retained passage.",
    }])

    packet = build_evidence_packet(evidence, [source], question, facets=facet)
    citation_excerpt = packet.claims[0].passages[0].excerpt
    assert citation_excerpt == source.extracted_text
    assert "PostgreSQL" in citation_excerpt
    assert citation_excerpt in source.extracted_text


@pytest.mark.parametrize(("subject", "excerpt"), [
    ("SQLite", "SQLite's single-writer architecture limits concurrent write throughput."),
    ("SQLite", "Only one write transaction can commit at a time. SQLite serializes writers."),
    ("PostgreSQL", "PostgreSQL uses MVCC, allowing concurrent reads and writes without blocking."),
])
def test_concurrent_write_facets_match_common_precise_wording(subject, excerpt):
    facets = material_facets("Compare SQLite and PostgreSQL for concurrent writes.", [])
    source = Source(url="https://example.org/databases", title="Database comparison", source_id="ref",
                    extracted_text=excerpt)
    target = next(facet for facet in facets if facet.subject == subject)
    other = next(facet for facet in facets if facet.subject != subject)
    assert passage_relevant(target, excerpt, source)
    assert not passage_relevant(other, excerpt, source)


def test_experimental_sqlite_write_mode_does_not_describe_default_concurrency():
    question = "Compare SQLite and PostgreSQL for concurrent write handling."
    excerpt = ("SQLite has an experimental mode called BEGIN CONCURRENT that permits concurrent write "
               "transactions when they do not modify the same pages.")
    source = Source(url="https://example.org/sqlite", title="SQLite concurrency", source_id="sqlite",
                    extracted_text=excerpt)
    sqlite_facet = next(facet for facet in material_facets(question, []) if facet.subject == "SQLite")

    assert not passage_relevant(sqlite_facet, excerpt, source)


@pytest.mark.parametrize("text", [
    "Zero configuration; the database is a file. No users, ports, or daemons Alder",
    "Alder: compression, mode, and properties",
    "It is unclear whether Alder supports compression.",
    "Alder reports the results of Beech's compression tests.",
    "Beech offers compression, while Alder supports transparency.",
    "Alder is mentioned in a discussion of compression.",
    "Alder has no documentation establishing whether compression is supported.",
    "Alder is cited by the compression working group.",
])
def test_rival_or_ambiguous_text_cannot_answer_target_facet(text):
    facet = material_facets("Compare Alder and Beech for compression.", [])[0]
    source = Source(url="https://example.org/reference", title="Alder and Beech", extracted_text=text)
    assert not passage_relevant(facet, text, source)


def test_qualifier_does_not_carry_between_unrelated_source_scopes():
    text = "Lists are mutable while tuples are immutable."
    source = Source(url="https://example.org/reference", title="Sequence types in another language", extracted_text=text)
    facet = material_facets("Compare Python list and tuple for mutability.", [])[0]
    assert not passage_relevant(facet, text, source)


def test_qualified_version_cannot_be_shortened_to_bare_product():
    text = "Widget supports compression and remote use."
    source = Source(url="https://example.org/reference", title="Widget version 2.0", extracted_text=text)
    facet = material_facets("Compare Widget version 3.0 and Companion for compression.", [])[0]
    assert not passage_relevant(facet, text, source)


def test_candidate_keeps_exact_excerpt_but_maps_only_its_supported_predicate():
    text = "Alder uses hardware compression while Beech offers transparency."
    source = Source(url="https://example.org/reference", title="Image formats", source_id="ref", extracted_text=text)
    question = "Compare Alder and Beech for compression and transparency."
    facets = material_facets(question, [])
    passages = _candidate_passages(question, [source], facets=facets)
    assert [(passage.text, passage.facet_ids) for passage in passages.values()] == [(text, ("facet-1", "facet-4"))]


def test_topical_passages_are_candidates_without_support_hints():
    text = "Alder is mentioned in a discussion of compression. Beech has no documentation on compression."
    source = Source(url="https://example.org/reference", title="Alder and Beech", source_id="ref", extracted_text=text)
    question = "Compare Alder and Beech for compression."
    passages = _candidate_passages(question, [source], facets=material_facets(question, []))
    assert passages
    assert all(not passage.facet_ids for passage in passages.values())


def test_numeric_columns_without_subject_headers_do_not_inherit_the_article_subject():
    text = "Usable capacity 32 bytes 128 bytes. Data payload uses the available space."
    facet = material_facets("Compare Alder and Beech for usable capacity.", [])[0]
    source = Source(url="https://example.org/reference", title="Alder reference", extracted_text=text)
    assert not passage_relevant(facet, text, source)


def test_conversion_article_does_not_assign_unqualified_claim_to_destination():
    text = "Converting cannot recover detail the original compression already discarded."
    facet = material_facets("Compare Ember and Quartz for compression.", [])[0]
    source = Source(url="https://example.org/reference", title="Convert QZ to Ember", extracted_text=text)
    assert not passage_relevant(facet, text, source)


def test_named_third_entity_cannot_inherit_subject_specific_page_title():
    question = "Compare SQLite and PostgreSQL for operational overhead."
    facets = material_facets(question, [])
    wrong = "MySQL is client-server, handles concurrent connections well, and needs a server process."
    direct = "SQLite requires no separate server process for local access."
    generic = "Requires no separate server process for local access."
    generic_article = "The database requires no separate server process for local access."
    generic_demonstrative = "This engine requires no separate server process for local access."
    source = Source(url="https://example.org/what-is-sqlite", title="What Is SQLite?",
                    source_id="sqlite", extracted_text="\n\n".join((wrong, direct, generic)))
    sqlite_facet, postgres_facet = facets
    assert not passage_relevant(sqlite_facet, wrong, source)
    assert not passage_relevant(postgres_facet, wrong, source)
    assert passage_relevant(sqlite_facet, direct, source)
    assert not passage_relevant(sqlite_facet, f"{direct} {wrong}", source)
    assert not passage_relevant(sqlite_facet, generic, source)
    assert not passage_relevant(sqlite_facet, generic_article, source)
    assert not passage_relevant(sqlite_facet, generic_demonstrative, source)
    sqlite_only = source.model_copy(update={"extracted_text": "\n\n".join((direct, generic, generic_article, generic_demonstrative))})
    assert passage_relevant(sqlite_facet, generic_article, sqlite_only)
    assert passage_relevant(sqlite_facet, generic_demonstrative, sqlite_only)
    passages = _candidate_passages(question, [source], facets=facets)
    assert all(sqlite_facet.id not in item.facet_ids for item in passages.values() if item.text == wrong)

    class SelectWrong:
        def generate(self, request):
            payload = json.loads(request.messages[-1].content)
            passage = next(item for item in payload["sources"][0]["passages"] if item["text"] == wrong)
            return ModelResponse(text=json.dumps({"findings": [{"passage_ids": [passage["id"]]}]}),
                                 provider="test", model="test", finish_reason="stop")

    report = evaluate_evidence(ResearchRequest(question=question), [source], SelectWrong(), facets=facets)
    assert not report.assessments

    def cited_status(excerpt, *, semantic=False, cited_source=source):
        citation = ResolvedCitation(number=1, claim_id="claim-1", source_id="sqlite",
                                    title=cited_source.title, url=cited_source.url, excerpt=excerpt)
        packet = EvidencePacket() if not semantic else EvidencePacket(claims=[{
            "id": "claim-1", "text": excerpt, "status": "verified", "passages": [{
                "source_id": "sqlite", "title": source.title, "url": source.url, "excerpt": excerpt,
            }],
        }])
        record = SynthesisRecord(packet=packet, citations=(citation,), mode="deterministic_evidence")
        support = {sqlite_facet.id: frozenset({"claim-1:1"})} if semantic else None
        return assess_coverage(facets, EvidenceReport(), record, [cited_source], semantic_support=support)[0].status

    assert cited_status(wrong) == "unanswered"
    assert cited_status(wrong, semantic=True) == "unanswered"
    assert cited_status(direct) == "supported"
    assert cited_status(generic_article, cited_source=sqlite_only) == "supported"


def test_overhead_requires_explicit_mechanism_or_unambiguous_same_paragraph_owner():
    question = "Compare SQLite and PostgreSQL for operational overhead."
    sqlite_facet, postgres_facet = material_facets(question, [])
    direct_sqlite = "SQLite is a self-contained database that runs without a server."
    opinion = "SQLite is better when you want zero operational overhead."
    postgres_paragraph = ("PostgreSQL is a full client-server relational database. "
                          "It handles complex workloads. It requires a server, connection management, and ongoing administration.")
    source = Source(url="https://example.org/compare", title="Database comparison", source_id="ref",
                    extracted_text="\n\n".join((direct_sqlite, opinion, postgres_paragraph)))
    assert passage_relevant(sqlite_facet, direct_sqlite, source)
    assert not passage_relevant(postgres_facet, direct_sqlite, source)
    assert not passage_relevant(sqlite_facet, opinion, source)
    assert passage_relevant(postgres_facet, postgres_paragraph, source)
    assert not passage_relevant(sqlite_facet, postgres_paragraph, source)
    assert not passage_relevant(postgres_facet, "It requires a server, connection management, and ongoing administration.", source)
    official_intro = Source(url="https://www.postgresql.org/docs/7.4/admin.html", title="PostgreSQL Server Administration",
                            source_id="old-doc", extracted_text="The first chapters help new users set up their own server.")
    assert not passage_relevant(postgres_facet, official_intro.extracted_text, official_intro)
    assert passage_relevant(postgres_facet,
                            "PostgreSQL requires a server, connection management, and ongoing administration.",
                            official_intro)
    assert not passage_relevant(postgres_facet, "PostgreSQL is a full client-server relational database.\n\nIt requires ongoing administration.", source)
    assert not passage_relevant(postgres_facet, "PostgreSQL and SQLite are discussed together. It requires ongoing administration.", source)
    assert not passage_relevant(postgres_facet, "MySQL is client-server. It requires ongoing administration.", source)
    assert not passage_relevant(postgres_facet, "PostgreSQL is client-server. SQLite has a file. It requires ongoing administration.", source)


def test_page_title_repeated_as_extracted_text_is_not_direct_comparison_evidence():
    title = "PostgreSQL MVCC Explained: How Concurrent Reads and Writes Work Without Locks"
    facets = material_facets("Compare SQLite and PostgreSQL for concurrent writes.", [])
    source = Source(url="https://example.org/postgres-mvcc", title=title,
                    source_id="ref", extracted_text=title)
    assert not passage_relevant(facets[1], title, source)


def test_retained_overhead_paragraphs_receive_distinct_strict_facet_ids():
    question = "Compare SQLite and PostgreSQL for concurrent write handling and operational overhead. Address both databases for both criteria."
    facets = material_facets(question, [])
    postgres = ("SQLite vs PostgreSQL\n\nPostgreSQL is a full client-server relational database. "
                "It handles massive concurrent workloads, complex queries, and terabytes of data. "
                "It requires a server, connection management, and ongoing administration.")
    sqlite = "SQLite is a self-contained database that runs without a server."
    mysql = "MySQL is client-server, handles concurrent connections well, and needs a server process."
    source = Source(url="https://example.org/what-is-sqlite", title="What Is SQLite?", source_id="ref",
                    extracted_text="\n\n".join((postgres, sqlite, mysql)))
    passages = _candidate_passages(question, [source], facets=facets)
    assert any(item.text == postgres and facets[3].id in item.facet_ids for item in passages.values())
    assert any(sqlite in item.text and facets[2].id in item.facet_ids for item in passages.values())
    assert all(not item.facet_ids for item in passages.values() if item.text == mysql)


@pytest.mark.parametrize("ambiguous", [
    "PostgreSQL and MySQL are compared. It requires ongoing administration.",
    "PostgreSQL, Oracle are compared. It requires ongoing administration.",
    "PostgreSQL and SQLite are compared. It requires ongoing administration.",
    "PostgreSQL uses MVCC. MySQL is also discussed. It requires ongoing administration.",
    "PostgreSQL uses MVCC. SQLite appears later in this paragraph. It requires ongoing administration.",
])
def test_pronoun_with_multiple_possible_database_owners_cannot_cover_overhead(ambiguous):
    facets = material_facets("Compare SQLite and PostgreSQL for operational overhead.", [])
    source = Source(url="https://example.org/postgres", title="PostgreSQL guide", source_id="ref",
                    extracted_text=ambiguous)
    assert not passage_relevant(facets[0], ambiguous, source)
    assert not passage_relevant(facets[1], ambiguous, source)
    citation = ResolvedCitation(number=1, claim_id="claim-1", source_id="ref",
                                title=source.title, url=source.url, excerpt=ambiguous)
    record = SynthesisRecord(packet=EvidencePacket(), citations=(citation,), mode="deterministic_evidence")
    assert [facet.status for facet in assess_coverage(facets, EvidenceReport(), record, [source])] == [
        "unanswered", "unanswered",
    ]


def test_pronoun_single_owner_chain_remains_attributable():
    passage = "PostgreSQL uses MVCC. It requires a server and ongoing administration."
    facets = material_facets("Compare SQLite and PostgreSQL for operational overhead.", [])
    source = Source(url="https://example.org/postgres", title="PostgreSQL guide", source_id="ref",
                    extracted_text=passage)
    assert passage_relevant(facets[1], passage, source)
    assert not passage_relevant(facets[0], passage, source)


@pytest.mark.parametrize("passage", [
    "SQLite wins significantly on reads, Postgres wins on write concurrency.",
    "Postgres wins on write concurrency, SQLite wins significantly on reads.",
])
def test_comma_separated_subject_predicates_keep_their_own_comparison_facets(passage):
    question = "Compare SQLite and PostgreSQL for concurrent write handling and operational overhead."
    facets = material_facets(question, [])
    source = Source(url="https://example.org/compare", title="SQLite vs PostgreSQL",
                    source_id="ref", extracted_text=passage)
    assert not passage_relevant(facets[0], passage, source)
    assert passage_relevant(facets[1], passage, source)
    citation = ResolvedCitation(number=1, claim_id="claim-1", source_id="ref",
                                title=source.title, url=source.url, excerpt=passage)
    record = SynthesisRecord(packet=EvidencePacket(), citations=(citation,), mode="deterministic_evidence")
    coverage = assess_coverage(facets, EvidenceReport(), record, [source])
    assert [(facet.subject, facet.status) for facet in coverage] == [
        ("SQLite", "unanswered"), ("PostgreSQL", "supported"),
        ("SQLite", "unanswered"), ("PostgreSQL", "unanswered"),
    ]
