from datetime import date

import pytest

from app.logic.validation import (
    validate_session_date,
    validate_set,
    validate_template_items,
)


@pytest.mark.parametrize("weight", ["0", "0.0", "0,0", 0, 0.0])
def test_zero_weight_is_valid(weight):
    assert validate_set(weight, "5") == (0.0, 5)


@pytest.mark.parametrize("weight", ["62.5", "62,5", 62.5])
def test_decimal_weight_accepts_dot_or_comma(weight):
    assert validate_set(weight, "8") == (62.5, 8)


def test_integer_weight_is_valid():
    assert validate_set("100", "5") == (100.0, 5)


@pytest.mark.parametrize("weight", ["-0.1", "-10", -5])
def test_negative_weight_is_rejected(weight):
    with pytest.raises(ValueError):
        validate_set(weight, "5")


@pytest.mark.parametrize("weight", ["abc", "12a", "NaN", "inf", "1,2,3"])
def test_non_numeric_weight_is_rejected(weight):
    with pytest.raises(ValueError):
        validate_set(weight, "5")


@pytest.mark.parametrize(
    "reps",
    ["0", 0, "-1", -3, "2.5", 2.5, "dos", "nan", "inf"],
)
def test_invalid_reps_are_rejected(reps):
    with pytest.raises(ValueError):
        validate_set("50", reps)


@pytest.mark.parametrize(
    ("weight", "reps"),
    [
        ("", "5"),
        ("50", ""),
        (None, "5"),
        ("50", None),
        ("   ", "5"),
        ("50", "   "),
    ],
)
def test_set_with_only_one_field_is_rejected(weight, reps):
    with pytest.raises(ValueError):
        validate_set(weight, reps)


@pytest.mark.parametrize(
    ("weight", "reps"),
    [
        ("", ""),
        (None, None),
        ("   ", "  "),
        ("", None),
    ],
)
def test_empty_set_is_omitted(weight, reps):
    assert validate_set(weight, reps) is None


def test_today_is_accepted_as_session_date():
    today = date(2026, 11, 28)

    assert validate_session_date(today, today) == today


def test_past_date_is_accepted_as_session_date():
    today = date(2026, 11, 28)
    past = date(2026, 11, 20)

    assert validate_session_date(past, today) == past


def test_future_date_is_rejected_as_session_date():
    today = date(2026, 11, 28)
    future = date(2026, 11, 29)

    with pytest.raises(ValueError):
        validate_session_date(future, today)


def test_valid_template_items_are_returned_with_integers():
    items = [
        {"exercise_id": 1, "planned_sets": "3", "planned_reps": "10"},
        {"exercise_id": 2, "planned_sets": 4, "planned_reps": 8},
    ]

    assert validate_template_items(items) == [
        {"exercise_id": 1, "planned_sets": 3, "planned_reps": 10},
        {"exercise_id": 2, "planned_sets": 4, "planned_reps": 8},
    ]


def test_empty_template_is_valid():
    assert validate_template_items([]) == []


def test_repeated_exercise_is_rejected():
    items = [
        {"exercise_id": 1, "planned_sets": 3, "planned_reps": 10},
        {"exercise_id": 1, "planned_sets": 4, "planned_reps": 8},
    ]

    with pytest.raises(ValueError):
        validate_template_items(items)


@pytest.mark.parametrize("field", ["planned_sets", "planned_reps"])
@pytest.mark.parametrize("value", [0, -1, "0", "2.5", 2.5, "dos"])
def test_planned_values_must_be_positive_integers(field, value):
    item = {"exercise_id": 1, "planned_sets": 3, "planned_reps": 10}
    item[field] = value

    with pytest.raises(ValueError):
        validate_template_items([item])
