from datetime import date

from app.logic.templates import resolve_version, version_for_session


def version(version_id, weekday, valid_from, is_rest=0):
    return {
        "id": version_id,
        "weekday": weekday,
        "valid_from": valid_from,
        "is_rest": is_rest,
    }


def test_single_version_is_returned_when_it_is_valid():
    only_version = version(1, 0, date(2026, 1, 5))

    assert resolve_version([only_version], 0, date(2026, 1, 5)) is only_version


def test_latest_version_valid_on_the_date_wins():
    older = version(1, 0, date(2026, 1, 5))
    newer = version(2, 0, date(2026, 1, 12))

    assert resolve_version([older, newer], 0, date(2026, 1, 19)) is newer


def test_future_version_is_ignored():
    current = version(1, 0, date(2026, 1, 5))
    future = version(2, 0, date(2026, 1, 12))

    assert resolve_version([current, future], 0, date(2026, 1, 10)) is current


def test_date_before_first_version_returns_none():
    only_version = version(1, 0, date(2026, 1, 5))

    assert resolve_version([only_version], 0, date(2026, 1, 4)) is None


def test_weekday_without_versions_returns_none():
    monday = version(1, 0, date(2026, 1, 5))

    assert resolve_version([monday], 3, date(2026, 1, 7)) is None


def test_other_weekdays_are_ignored():
    monday = version(1, 0, date(2026, 1, 5))
    wednesday = version(2, 2, date(2026, 1, 7))

    assert resolve_version([monday, wednesday], 2, date(2026, 1, 7)) is wednesday


def test_empty_versions_returns_none():
    assert resolve_version([], 0, date(2026, 1, 5)) is None


def test_session_version_uses_the_version_valid_on_the_date():
    older = version(1, 0, date(2026, 1, 5))
    newer = version(2, 0, date(2026, 1, 12))

    assert version_for_session([older, newer], 0, date(2026, 1, 8)) is older


def test_session_version_before_the_first_version_returns_the_first_one():
    first = version(1, 0, date(2026, 1, 5))
    second = version(2, 0, date(2026, 1, 12))

    assert version_for_session([second, first], 0, date(2026, 1, 1)) is first


def test_session_version_without_versions_returns_none():
    monday = version(1, 0, date(2026, 1, 5))

    assert version_for_session([monday], 3, date(2026, 1, 7)) is None
