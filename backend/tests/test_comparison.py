import pytest

from app.coverage import material_facets, passage_relevant
from app.evidence import _candidate_passages
from app.models.source import Source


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
