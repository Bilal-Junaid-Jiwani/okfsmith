"""Chat REPL ``/search`` temporal replay (0.11.0).

The CLI (``okfsmith search --as-of``), the MCP ``search`` tool's ``as_of``
parameter, and the dashboard ``GET /api/v1/search`` all replay validity
windows and supersession at an ISO-8601 instant through the shared BM25
engine — but the chat REPL's ``/search`` slash command never accepted the
flags, so it was the one search interface stuck at "now". These tests pin
the chat slice: ``/search <keywords> [--as-of <date>] [--include-superseded]``
forwards to the MCP ``search`` tool, which already enforces the tools'
"never an exception" contract for garbage ``--as-of`` values.
"""

from __future__ import annotations

import io
from pathlib import Path

import pytest
from rich.console import Console

from okfsmith.cli.chat import ChatSession, _parse_search_arg
from okfsmith.core.bundle import Bundle


def _write_temporal_pair(kb: Path) -> None:
    """``policy-v1`` superseded by ``policy-v2`` (``valid_from`` 2026-10-20).

    Mirrors the CLI/MCP/dashboard temporal fixtures.
    """
    bundle = Bundle(kb)
    bundle.write_concept(
        "policy-v1",
        {"title": "Refund Policy v1", "type": "policy"},
        "The old refund policy allows returns within 14 days of purchase.",
    )
    bundle.write_concept(
        "policy-v2",
        {
            "title": "Refund Policy v2",
            "type": "policy",
            "supersedes": ["policy-v1"],
            "valid_from": "2026-10-20",
        },
        "The new refund policy allows returns within 30 days of purchase.",
    )


@pytest.fixture()
def session(tmp_path: Path) -> ChatSession:
    kb = tmp_path / "kb"
    _write_temporal_pair(kb)
    console = Console(file=io.StringIO(), width=100)
    return ChatSession(
        Bundle.load(kb), kb, backend=None, console=console
    )


@pytest.fixture(autouse=True)
def _isolated_history(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OKFSMITH_HISTORY_FILE", str(tmp_path / "hist"))


def _out(session: ChatSession) -> str:
    return session.console.file.getvalue()  # type: ignore[union-attr]


class TestParseSearchArg:
    def test_plain_keywords_unchanged(self) -> None:
        assert _parse_search_arg("refund policy") == (
            "refund policy",
            None,
            False,
            None,
            None,
            None,
        )

    def test_flags_anywhere(self) -> None:
        assert _parse_search_arg(
            "--as-of 2026-10-01 refund --include-superseded"
        ) == ("refund", "2026-10-01", True, None, None, None)

    def test_as_of_equals_form(self) -> None:
        assert _parse_search_arg("refund --as-of=2026-10-01") == (
            "refund",
            "2026-10-01",
            False,
            None,
            None,
            None,
        )

    def test_quoted_phrase_survives(self) -> None:
        # The quotes stay in the keywords: the search engine only treats
        # a span as a phrase while the quotes are there, so stripping
        # them (the old shlex behaviour) silently degraded a phrase
        # search to bare terms whenever any flag was present.
        assert _parse_search_arg('"refund policy" --as-of 2026-10-01') == (
            '"refund policy"',
            "2026-10-01",
            False,
            None,
            None,
            None,
        )

    def test_excluded_phrase_survives(self) -> None:
        assert _parse_search_arg(
            'billing -"deprecated stuff" --limit 5'
        ) == (
            'billing -"deprecated stuff"',
            None,
            False,
            None,
            None,
            5,
        )

    def test_quoted_flag_values_are_unquoted(self) -> None:
        assert _parse_search_arg('refund --type "human reviewed"') == (
            "refund",
            None,
            False,
            "human reviewed",
            None,
            None,
        )
        assert _parse_search_arg('refund --as-of="2026-10-01"') == (
            "refund",
            "2026-10-01",
            False,
            None,
            None,
            None,
        )

    def test_unbalanced_quote_keeps_rest_as_keywords(self) -> None:
        # Matches the engine's unbalanced-quote rule (the rest of the
        # input is one phrase); never a crash, never a swallowed flag.
        assert _parse_search_arg('"refund policy --limit 5') == (
            '"refund policy --limit 5',
            None,
            False,
            None,
            None,
            None,
        )

    def test_flags_only_is_unusable(self) -> None:
        assert _parse_search_arg("--as-of 2026-10-01") == (
            None,
            None,
            None,
            None,
            None,
            None,
        )

    def test_as_of_without_value_is_unusable(self) -> None:
        assert _parse_search_arg("refund --as-of") == (
            None,
            None,
            None,
            None,
            None,
            None,
        )

    def test_type_and_tier_flags(self) -> None:
        assert _parse_search_arg("refund --type guide --tier human-reviewed") == (
            "refund",
            None,
            False,
            "guide",
            "human-reviewed",
            None,
        )

    def test_filter_flags_anywhere_and_equals_form(self) -> None:
        assert _parse_search_arg("--tier=Guide refund --type=policy") == (
            "refund",
            None,
            False,
            "policy",
            "Guide",
            None,
        )

    def test_filter_flag_without_value_is_unusable(self) -> None:
        assert _parse_search_arg("refund --type") == (
            None,
            None,
            None,
            None,
            None,
            None,
        )
        assert _parse_search_arg("refund --tier=") == (
            None,
            None,
            None,
            None,
            None,
            None,
        )


class TestSlashSearchTemporal:
    def test_as_of_past_resurrects_superseded(self, session: ChatSession) -> None:
        # Before policy-v2's valid_from, the old policy was current — and
        # the legacy "now" pre-check must NOT swallow this resurrection.
        session.handle_slash("/search refund --as-of 2026-10-01")
        out = _out(session)
        assert "policy-v1" in out
        assert "as of 2026-10-01" in out
        assert "No concepts match" not in out

    def test_as_of_future_keeps_supersession(self, session: ChatSession) -> None:
        session.handle_slash("/search refund --as-of 2027-01-01")
        out = _out(session)
        assert "policy-v2" in out
        assert "policy-v1" not in out

    def test_include_superseded_shows_both(self, session: ChatSession) -> None:
        session.handle_slash("/search refund --include-superseded")
        out = _out(session)
        assert "policy-v1" in out
        assert "policy-v2" in out

    def test_default_still_hides_superseded(self, session: ChatSession) -> None:
        session.handle_slash("/search refund")
        out = _out(session)
        assert "policy-v2" in out
        assert "policy-v1" not in out

    def test_garbage_as_of_is_clean_error_not_exception(
        self, session: ChatSession
    ) -> None:
        assert session.handle_slash("/search refund --as-of not-a-date") is None
        assert "Error:" in _out(session)
        assert "not-a-date" in _out(session)

    def test_as_of_without_value_prints_usage(
        self, session: ChatSession
    ) -> None:
        session.handle_slash("/search refund --as-of")
        assert "Usage:" in _out(session)
        assert "/search <keywords>" in _out(session)

    def test_help_lists_temporal_flags(self, session: ChatSession) -> None:
        session.handle_slash("/help")
        assert "--as-of" in _out(session)
        assert "--include-superseded" in _out(session)


def _write_filter_trio(kb: Path) -> None:
    """Three ``refund`` concepts of mixed type and trust tier.

    Mirrors the CLI/MCP/dashboard filter fixtures.
    """
    bundle = Bundle(kb)
    bundle.write_concept(
        "notes/alpha",
        {"type": "Note", "title": "Alpha"},
        "refund " * 10,
    )
    bundle.write_concept(
        "guides/beta",
        {
            "type": "Guide",
            "title": "Beta",
            "verified": [{"by": "human:alice"}],
        },
        "refund policy note",
    )
    bundle.write_concept(
        "notes/gamma",
        {
            "type": "Note",
            "title": "Gamma",
            "verified": [{"by": "process:nightly"}],
        },
        "refund",
    )


@pytest.fixture()
def filter_session(tmp_path: Path) -> ChatSession:
    kb = tmp_path / "kb"
    _write_filter_trio(kb)
    console = Console(file=io.StringIO(), width=100)
    return ChatSession(Bundle.load(kb), kb, backend=None, console=console)


class TestSlashSearchFilters:
    """``/search --type`` / ``--tier``: chat parity with the CLI (0.12.0)."""

    def test_type_flag_narrows(self, filter_session: ChatSession) -> None:
        filter_session.handle_slash("/search refund --type guide")
        out = _out(filter_session)
        assert "guides/beta" in out
        assert "notes/alpha" not in out
        assert "notes/gamma" not in out

    def test_tier_flag_narrows(self, filter_session: ChatSession) -> None:
        filter_session.handle_slash("/search refund --tier human-reviewed")
        out = _out(filter_session)
        assert "guides/beta" in out
        assert "notes/alpha" not in out

    def test_plain_search_unchanged(self, filter_session: ChatSession) -> None:
        # No flags: the legacy path still lists every match.
        filter_session.handle_slash("/search refund")
        out = _out(filter_session)
        assert "notes/alpha" in out
        assert "guides/beta" in out
        assert "notes/gamma" in out

    def test_garbage_tier_is_clean_error_not_exception(
        self, filter_session: ChatSession
    ) -> None:
        assert (
            filter_session.handle_slash("/search refund --tier bogus") is None
        )
        assert "Error:" in _out(filter_session)

    def test_help_lists_filter_flags(self, filter_session: ChatSession) -> None:
        filter_session.handle_slash("/help")
        assert "--type" in _out(filter_session)
        assert "--tier" in _out(filter_session)


class TestParseSearchLimit:
    """``/search --limit`` / ``-n``: chat parity with the CLI (0.13.0)."""

    def test_limit_space_form(self) -> None:
        assert _parse_search_arg("refund --limit 2") == (
            "refund",
            None,
            False,
            None,
            None,
            2,
        )

    def test_limit_equals_form(self) -> None:
        assert _parse_search_arg("refund --limit=3") == (
            "refund",
            None,
            False,
            None,
            None,
            3,
        )

    def test_limit_n_alias(self) -> None:
        assert _parse_search_arg("refund -n 1") == (
            "refund",
            None,
            False,
            None,
            None,
            1,
        )

    def test_limit_anywhere_with_other_flags(self) -> None:
        assert _parse_search_arg(
            "--limit 2 refund --type note"
        ) == ("refund", None, False, "note", None, 2)

    def test_limit_without_value_is_unusable(self) -> None:
        assert _parse_search_arg("refund --limit") == (
            None,
            None,
            None,
            None,
            None,
            None,
        )

    def test_limit_non_numeric_is_unusable(self) -> None:
        assert _parse_search_arg("refund --limit many") == (
            None,
            None,
            None,
            None,
            None,
            None,
        )
        assert _parse_search_arg("refund --limit=") == (
            None,
            None,
            None,
            None,
            None,
            None,
        )

    def test_limit_non_positive_is_unusable(self) -> None:
        assert _parse_search_arg("refund --limit 0") == (
            None,
            None,
            None,
            None,
            None,
            None,
        )
        assert _parse_search_arg("refund --limit -1") == (
            None,
            None,
            None,
            None,
            None,
            None,
        )


class TestSlashSearchLimit:
    """``/search --limit``: the cap actually caps (0.13.0)."""

    def test_limit_caps_results(self, filter_session: ChatSession) -> None:
        filter_session.handle_slash("/search refund --limit 1")
        out = _out(filter_session)
        assert "1 result(s)" in out
        assert "notes/alpha" in out
        assert "guides/beta" not in out
        assert "notes/gamma" not in out

    def test_limit_n_alias_caps_results(self, filter_session: ChatSession) -> None:
        filter_session.handle_slash("/search refund -n 2")
        out = _out(filter_session)
        assert "2 result(s)" in out

    def test_limit_combines_with_type_filter(
        self, filter_session: ChatSession
    ) -> None:
        filter_session.handle_slash("/search refund --type note --limit 1")
        out = _out(filter_session)
        assert "1 result(s)" in out
        assert "guides/beta" not in out

    def test_limit_above_match_count_shows_all(
        self, filter_session: ChatSession
    ) -> None:
        filter_session.handle_slash("/search refund --limit 50")
        out = _out(filter_session)
        assert "3 result(s)" in out
        assert "notes/alpha" in out
        assert "guides/beta" in out
        assert "notes/gamma" in out

    def test_bad_limit_prints_usage(self, filter_session: ChatSession) -> None:
        filter_session.handle_slash("/search refund --limit many")
        out = _out(filter_session)
        assert "Usage:" in out
        assert "--limit" in out

    def test_help_lists_limit_flag(self, filter_session: ChatSession) -> None:
        filter_session.handle_slash("/help")
        assert "--limit" in _out(filter_session)


def _write_phrase_bundle(kb: Path) -> None:
    """Adjacent vs scattered phrase words, plus an excludable phrase."""
    bundle = Bundle(kb)
    bundle.write_concept(
        "adjacent",
        {"title": "Adjacent", "type": "policy"},
        "Our refund policy covers returns within thirty days.",
    )
    bundle.write_concept(
        "scattered",
        {"title": "Scattered", "type": "policy"},
        "Refunds are handled by support. The policy document lives "
        "elsewhere, far apart in this text " + "filler " * 40
        + "and policy appears again here.",
    )
    bundle.write_concept(
        "deprecated-doc",
        {"title": "Deprecated billing", "type": "guide"},
        "Billing guide. deprecated stuff is mentioned here.",
    )
    bundle.write_concept(
        "billing-clean",
        {"title": "Billing clean", "type": "guide"},
        "Billing guide for invoices.",
    )


@pytest.fixture()
def phrase_session(tmp_path: Path) -> ChatSession:
    kb = tmp_path / "kb"
    _write_phrase_bundle(kb)
    console = Console(file=io.StringIO(), width=100)
    return ChatSession(Bundle.load(kb), kb, backend=None, console=console)


class TestSlashSearchPhrases:
    """Quoted phrases keep phrase meaning when a flag is present (0.41.13).

    ``/search "refund policy" --limit 5`` used to strip the quotes while
    splitting the arguments (``shlex``), so the phrase silently degraded
    to bare terms and the scattered document matched — while the same
    phrase with no flag (the legacy path, raw argument) matched
    adjacently. The same applied to ``-"excluded phrase"`` spans, which
    degraded to a term exclusion plus a spurious include term.
    """

    def test_quoted_phrase_with_flag_matches_adjacent_only(
        self, phrase_session: ChatSession
    ) -> None:
        phrase_session.handle_slash('/search "refund policy" --limit 5')
        out = _out(phrase_session)
        assert "adjacent" in out
        assert "scattered" not in out

    def test_quoted_phrase_without_flag_matches_adjacent_only(
        self, phrase_session: ChatSession
    ) -> None:
        phrase_session.handle_slash('/search "refund policy"')
        out = _out(phrase_session)
        assert "adjacent" in out
        assert "scattered" not in out

    def test_excluded_phrase_with_flag_excludes(
        self, phrase_session: ChatSession
    ) -> None:
        phrase_session.handle_slash(
            '/search billing -"deprecated stuff" --limit 5'
        )
        out = _out(phrase_session)
        assert "billing-clean" in out
        assert "deprecated-doc" not in out
