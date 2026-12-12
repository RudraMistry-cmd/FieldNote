from app.nlp import bm25_scores, extract_keyphrases, jaccard_similarity, stemmed_tokens


def test_bm25_ranks_the_passage_matching_question_terms():
    scores = bm25_scores("sqlite concurrent", [
        "SQLite concurrent writes are supported.",
        "PostgreSQL supports concurrent transactions.",
        "A brief unrelated product overview.",
    ])
    assert scores[0] > scores[1] > scores[2]


def test_bm25_handles_empty_and_term_free_inputs():
    assert bm25_scores("anything", []) == []
    assert bm25_scores("the and to", ["the and to", "a or is"]) == [0.0, 0.0]


def test_local_token_normalization_and_keyphrase_extraction():
    assert "connect" in stemmed_tokens("connecting connections")
    assert jaccard_similarity("SQLite concurrent writes", "SQLite concurrent write") == 1.0
    assert "evidence quality" in extract_keyphrases("evidence quality improves evidence quality")
