"""Tests for the BM25 search core (``okfsmith.search``)."""

from __future__ import annotations

from pathlib import Path

import pytest

from okfsmith.core.bundle import Bundle
from okfsmith.search import (
    Query,
    SearchIndex,
    parse_query,
    search_bundle,
    stem,
    tokenize,
)


# ---------------------------------------------------------------- fixtures --
def make_bundle(root: Path) -> Bundle:
    """Hand-built fixture bundle for ranking-quality tests."""
    bundle = Bundle(root)
    bundle.write_concept(
        "alpha",
        {"title": "Knowledge Graph Basics", "description": "intro to graphs"},
        "Some filler body text with nothing special.",
    )
    bundle.write_concept(
        "beta",
        {"title": "Unrelated Notes"},
        "This body mentions knowledge graph deep inside a long paragraph.",
    )
    bundle.write_concept(
        "gamma",
        {"title": "Running Tips", "description": "how to run well"},
        "Lace up and go running every morning.",
    )
    bundle.write_concept(
        "delta",
        {"title": "Morning Run"},
        "A short run clears the head.",
    )
    bundle.write_concept(
        "epsilon",
        {"title": "Scattered Terms"},
        "We have knowledge zebra graph, but not together.",
    )
    # Ubiquitous term "commonword" everywhere; rare term only in zeta.
    for cid in ("alpha", "beta", "gamma", "delta", "epsilon"):
        concept = bundle.get(cid)
        assert concept is not None
        concept.body += " commonword"
    bundle.write_concept(
        "zeta",
        {"title": "Rare Find"},
        "commonword and the ultra rare zyxwvterm appear here.",
    )
    return bundle


@pytest.fixture()
def bundle(tmp_path: Path) -> Bundle:
    return make_bundle(tmp_path)


# ------------------------------------------------------------- tokenizer ----
class TestTokenize:
    def test_lowercase_and_split(self):
        assert tokenize("Hello, World!") == ["hello", "world"]

    def test_splits_on_non_alphanumeric_runs(self):
        assert tokenize("foo---bar_baz.qux") == ["foo", "bar", "baz", "qux"]

    def test_drops_stopwords(self):
        assert tokenize("the quick brown fox") == ["quick", "brown", "fox"]

    def test_stopword_only_is_empty(self):
        assert tokenize("the and of to a") == []

    def test_empty_string(self):
        assert tokenize("") == []

    def test_unicode_tokens_folded(self):
        # Accents fold so a query typed without them still matches; the
        # same folding runs on documents and queries alike.
        assert tokenize("Café naïve") == ["cafe", "naive"]
        assert tokenize("cafe naive") == ["cafe", "naive"]

    def test_composed_and_decomposed_forms_agree(self):
        # NFC "café" and NFD "cafe" + combining acute are the same visible
        # word; they must not tokenize differently (the NFD form used to
        # lose its accent to the token split, the NFC form kept it).
        import unicodedata

        nfc = unicodedata.normalize("NFC", "Café Zürich")
        nfd = unicodedata.normalize("NFD", "Café Zürich")
        assert tokenize(nfc) == tokenize(nfd) == ["cafe", "zurich"]

    def test_letters_without_decomposition_fold(self):
        assert tokenize("Æsop œuvre smørgås Łódź") == [
            "aesop",
            "oeuvre",
            "smorga",  # folded "smorgas", then s-stemmed like any plural
            "lodz",
        ]
        assert tokenize("straße İstanbul") == ["strasse", "istanbul"]

    def test_compatibility_forms_fold(self):
        assert tokenize("ﬁle ＡＢＣ１２３") == ["file", "abc123"]

    def test_non_latin_scripts_keep_their_letters(self):
        assert tokenize("北京 Москва 한국어") == ["北京", "москва", "한국어"]

    def test_numbers_kept(self):
        assert tokenize("RFC 3986") == ["rfc", "3986"]

    def test_pure_function_no_mutation(self):
        text = "Running RUNNING"
        assert tokenize(text) == ["run", "run"]
        assert text == "Running RUNNING"


class TestStemmer:
    @pytest.mark.parametrize(
        "word,expected",
        [
            ("classes", "class"),  # sses -> ss
            ("studies", "studi"),  # ies -> i
            ("running", "run"),  # ing + undouble
            ("walked", "walk"),  # ed
            ("plays", "play"),  # trailing s
            ("cats", "cat"),
            ("bus", "bus"),  # too short to strip s
            ("as", "as"),  # length guard
            ("sing", "sing"),  # ing guard (stem would be < 3)
            ("feed", "feed"),  # ed guard
            ("glass", "glass"),  # ss left alone
            ("dogs", "dog"),
        ],
    )
    def test_stem_cases(self, word: str, expected: str):
        assert stem(word) == expected

    def test_stem_is_deterministic(self):
        assert stem("running") == stem("running")


# ---------------------------------------------------------- query parser ----
class TestParseQuery:
    def test_bare_terms(self):
        q = parse_query("knowledge graph")
        assert isinstance(q, Query)
        assert q.terms == ["knowledge", "graph"]
        assert q.phrases == []
        assert q.excluded == []

    def test_quoted_phrase(self):
        q = parse_query('"knowledge graph" basics')
        assert q.phrases == [["knowledge", "graph"]]
        assert q.terms == ["basic"]

    def test_exclusion(self):
        q = parse_query("graph -deprecated")
        assert q.terms == ["graph"]
        assert q.excluded == ["deprecat"]  # stem("deprecated")

    def test_excluded_phrase(self):
        q = parse_query('-"deprecated stuff"')
        assert q.excluded_phrases == [["deprecat", "stuff"]]
        assert q.phrases == []
        assert q.excluded == []
        assert q.terms == []

    def test_excluded_phrase_with_terms(self):
        q = parse_query('billing -"deprecated stuff"')
        assert q.terms == ["bill"]
        assert q.excluded_phrases == [["deprecat", "stuff"]]
        assert q.phrases == []

    def test_unbalanced_excluded_phrase(self):
        q = parse_query('-"foo bar')
        assert q.excluded_phrases == [["foo", "bar"]]
        assert q.phrases == []

    def test_empty_excluded_phrase_is_noop(self):
        q = parse_query('-""')
        assert q.excluded_phrases == []
        assert q.phrases == []
        assert q.is_empty

    def test_excluded_phrase_only_query_is_empty(self):
        assert parse_query('-"deprecated stuff"').is_empty

    def test_unbalanced_quote_is_phrase(self):
        q = parse_query('foo "bar baz')
        assert q.terms == ["foo"]
        assert q.phrases == [["bar", "baz"]]

    def test_empty_query(self):
        q = parse_query("")
        assert q.is_empty
        assert q.terms == [] and q.phrases == [] and q.excluded == []

    def test_whitespace_only(self):
        assert parse_query("   ").is_empty

    def test_stopword_only_query_is_empty(self):
        assert parse_query("the and of").is_empty

    def test_never_raises(self):
        for weird in ['"', '""', "-", "--", '"a', 'a"', '-"x y', "  "]:
            parse_query(weird)  # must not raise

    def test_multiple_phrases(self):
        q = parse_query('"red blue" "green yellow"')
        assert q.phrases == [["red", "blue"], ["green", "yellow"]]

    def test_phrase_terms_are_stemmed(self):
        q = parse_query('"running tests"')
        assert q.phrases == [["run", "test"]]


# ---------------------------------------------------------------- ranking ---
class TestRanking:
    def test_title_match_outranks_body_match(self, bundle: Bundle):
        hits = search_bundle(bundle, "knowledge graph")
        ids = [c.id for _, c in hits]
        # alpha: phrase in title (x3); beta: phrase only in body (x1)
        assert ids.index("alpha") < ids.index("beta")

    def test_stemming_matches_inflections(self, bundle: Bundle):
        ids = {c.id for _, c in search_bundle(bundle, "running")}
        assert {"gamma", "delta"} <= ids  # "running" matches "run"/"running"

    def test_accentless_query_matches_accented_body(self, tmp_path: Path):
        bundle = Bundle(tmp_path)
        bundle.write_concept(
            "notes",
            {"title": "Field Notes"},
            "The café in Zürich reviews naïve résumé drafts.",
        )
        bundle.write_concept("plain", {"title": "Plain"}, "nothing relevant")
        for query in ("cafe", "zurich", "naive", "resume", "café"):
            ids = [c.id for _, c in search_bundle(bundle, query)]
            assert ids == ["notes"], query
        # Phrases and exclusions fold the same way.
        ids = [c.id for _, c in search_bundle(bundle, '"naive resume"')]
        assert ids == ["notes"]
        assert search_bundle(bundle, "cafe -zurich") == []

    def test_phrase_requires_adjacency(self, bundle: Bundle):
        ids = [c.id for _, c in search_bundle(bundle, '"knowledge graph"')]
        assert "alpha" in ids and "beta" in ids
        assert "epsilon" not in ids  # "knowledge of the graph" is not adjacent

    def test_phrase_cannot_span_field_boundary(self, tmp_path: Path):
        bundle = Bundle(tmp_path)
        bundle.write_concept(
            "boundary",
            {"title": "Deep knowledge"},
            "graph theory basics",
        )
        # "knowledge" ends the title, "graph" opens the body: adjacent in
        # the weighted token stream, but the phrase occurs in no one field.
        assert search_bundle(bundle, '"knowledge graph"') == []

    def test_phrase_cannot_come_from_weight_repetition(self, tmp_path: Path):
        bundle = Bundle(tmp_path)
        bundle.write_concept("single", {"title": "Graph"}, "nodes and edges")
        # Title "Graph" is repeated x3 in the scored stream, so the old
        # adjacency check saw "graph graph" — the title itself never has it.
        assert search_bundle(bundle, '"graph graph"') == []

    def test_phrase_in_one_field_still_matches(self, tmp_path: Path):
        bundle = Bundle(tmp_path)
        bundle.write_concept(
            "desc",
            {"title": "Unrelated", "description": "knowledge graph primer"},
            "nothing about graphs here",
        )
        ids = [c.id for _, c in search_bundle(bundle, '"knowledge graph"')]
        assert ids == ["desc"]

    def test_exclusion_removes_hits(self, bundle: Bundle):
        ids = [c.id for _, c in search_bundle(bundle, "graph -basics")]
        assert "alpha" not in ids
        assert "beta" in ids

    def test_excluded_phrase_removes_hits(self, tmp_path: Path):
        bundle = Bundle(tmp_path)
        bundle.write_concept(
            "good", {"title": "Billing setup"}, "How to set up billing."
        )
        bundle.write_concept(
            "bad",
            {"title": "Old billing notes"},
            "deprecated stuff in billing.",
        )
        ids = [
            c.id
            for _, c in search_bundle(bundle, 'billing -"deprecated stuff"')
        ]
        assert ids == ["good"]

    def test_excluded_phrase_only_query_returns_empty(self, tmp_path: Path):
        bundle = Bundle(tmp_path)
        bundle.write_concept(
            "bad",
            {"title": "Old billing notes"},
            "deprecated stuff in billing.",
        )
        assert search_bundle(bundle, '-"deprecated stuff"') == []

    def test_excluded_phrase_cannot_span_field_boundary(self, tmp_path: Path):
        bundle = Bundle(tmp_path)
        bundle.write_concept(
            "boundary",
            {"title": "Deep deprecated"},
            "stuff and billing notes",
        )
        # "deprecated" ends the title, "stuff" opens the body: adjacent
        # in the weighted token stream, but the phrase occurs in no one
        # field, so the doc is NOT excluded.
        ids = [
            c.id
            for _, c in search_bundle(bundle, 'billing -"deprecated stuff"')
        ]
        assert ids == ["boundary"]

    def test_multiple_excluded_phrases_all_apply(self, tmp_path: Path):
        bundle = Bundle(tmp_path)
        bundle.write_concept(
            "good", {"title": "Billing setup"}, "How to set up billing."
        )
        bundle.write_concept(
            "bad-one",
            {"title": "Old billing notes"},
            "deprecated stuff in billing.",
        )
        bundle.write_concept(
            "bad-two",
            {"title": "Legacy billing"},
            "archived material about billing.",
        )
        ids = [
            c.id
            for _, c in search_bundle(
                bundle, 'billing -"deprecated stuff" -"archived material"'
            )
        ]
        assert ids == ["good"]

    def test_idf_demotes_ubiquitous_terms(self, bundle: Bundle):
        # "zyxwvterm" is rare, "commonword" is everywhere: the rare-only
        # concept must win a combined query.
        hits = search_bundle(bundle, "commonword zyxwvterm")
        assert hits and hits[0][1].id == "zeta"

    def test_scores_descending(self, bundle: Bundle):
        hits = search_bundle(bundle, "knowledge graph running")
        scores = [s for s, _ in hits]
        assert scores == sorted(scores, reverse=True)
        assert all(isinstance(s, float) for s in scores)

    def test_ties_broken_by_concept_id(self, tmp_path: Path):
        bundle = Bundle(tmp_path)
        # ids tokenize to equal-length streams ("1"/"2" both kept) so the
        # two docs tie on score; written out of id order on purpose.
        for cid in ("tie-2", "tie-1"):
            bundle.write_concept(
                cid, {"title": "Identical Title"}, "Identical body words."
            )
        hits = search_bundle(bundle, "identical")
        assert [c.id for _, c in hits] == ["tie-1", "tie-2"]

    def test_deterministic_across_runs(self, bundle: Bundle):
        first = [(s, c.id) for s, c in search_bundle(bundle, "knowledge graph run")]
        for _ in range(3):
            again = [(s, c.id) for s, c in search_bundle(bundle, "knowledge graph run")]
            assert again == first


# --------------------------------------------------------------- edge cases --
class TestEdgeCases:
    def test_empty_query_returns_empty(self, bundle: Bundle):
        assert search_bundle(bundle, "") == []
        assert search_bundle(bundle, "   ") == []

    def test_stopword_only_query_returns_empty(self, bundle: Bundle):
        assert search_bundle(bundle, "the and of") == []

    def test_no_matches_returns_empty(self, bundle: Bundle):
        assert search_bundle(bundle, "qqqzzz") == []

    def test_limit_respected(self, bundle: Bundle):
        hits = search_bundle(bundle, "knowledge", limit=1)
        assert len(hits) == 1

    def test_limit_zero_returns_empty(self, bundle: Bundle):
        assert search_bundle(bundle, "knowledge", limit=0) == []

    def test_empty_bundle(self, tmp_path: Path):
        assert search_bundle(Bundle(tmp_path), "anything") == []

    def test_search_index_api(self, bundle: Bundle):
        index = SearchIndex.from_bundle(bundle)
        hits = index.search("knowledge graph", limit=3)
        assert len(hits) <= 3
        assert all(isinstance(score, float) for score, _ in hits)
        # search() also treats blank queries as empty
        assert index.search("   ") == []

    def test_missing_frontmatter_fields(self, tmp_path: Path):
        bundle = Bundle(tmp_path)
        bundle.write_concept("bare", {}, "just a body mentioning mango")
        hits = search_bundle(bundle, "mango")
        assert [c.id for _, c in hits] == ["bare"]

    def test_tags_and_description_indexed(self, tmp_path: Path):
        bundle = Bundle(tmp_path)
        bundle.write_concept(
            "tagged",
            {"title": "Nope", "description": "kiwi fruit", "tags": ["papaya"]},
            "plain body",
        )
        assert {c.id for _, c in search_bundle(bundle, "kiwi")} == {"tagged"}
        assert {c.id for _, c in search_bundle(bundle, "papaya")} == {"tagged"}
