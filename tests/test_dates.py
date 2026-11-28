from datetime import date

from app.logic.dates import week_start


def test_week_start_on_monday_returns_same_day():
    monday = date(2026, 1, 5)

    assert week_start(monday) == monday


def test_week_start_midweek_returns_monday():
    wednesday = date(2026, 1, 7)

    assert week_start(wednesday) == date(2026, 1, 5)


def test_week_start_on_sunday_returns_monday():
    sunday = date(2026, 1, 11)

    assert week_start(sunday) == date(2026, 1, 5)


def test_week_start_crosses_month_boundary():
    sunday = date(2026, 3, 1)

    assert week_start(sunday) == date(2026, 2, 23)


def test_week_start_crosses_year_boundary():
    thursday = date(2026, 1, 1)

    assert week_start(thursday) == date(2025, 12, 29)
