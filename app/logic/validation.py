import math
from datetime import date


def validate_set(weight, reps):
    """Validate and normalize one set from form values.

    Returns ``(weight_kg, reps)`` when the set has data, or ``None`` when both
    fields are empty. Raises ``ValueError`` with a user-facing message when the
    set is invalid.
    """
    weight_is_empty = _is_empty(weight)
    reps_is_empty = _is_empty(reps)

    if weight_is_empty and reps_is_empty:
        return None
    if weight_is_empty or reps_is_empty:
        raise ValueError("Completá el peso y las repeticiones, o dejá la serie vacía.")

    return _parse_weight(weight), _parse_positive_int(
        reps, "Las repeticiones deben ser un entero mayor que 0."
    )


def validate_session_date(day: date, today: date) -> date:
    """Return ``day`` when it is not in the future; otherwise raise ValueError."""
    if day > today:
        raise ValueError("La fecha no puede ser posterior a hoy.")
    return day


def validate_template_items(items):
    """Validate template items and return them with integer planned values."""
    normalized = []
    seen_exercise_ids = set()

    for item in items:
        exercise_id = item["exercise_id"]
        if exercise_id in seen_exercise_ids:
            raise ValueError("Un ejercicio no puede repetirse en la misma plantilla.")
        seen_exercise_ids.add(exercise_id)

        normalized.append(
            {
                **item,
                "planned_sets": _parse_positive_int(
                    item["planned_sets"],
                    "Las series previstas deben ser un entero mayor que 0.",
                ),
                "planned_reps": _parse_positive_int(
                    item["planned_reps"],
                    "Las repeticiones previstas deben ser un entero mayor que 0.",
                ),
            }
        )

    return normalized


def normalize_exercise_name(name: str) -> tuple[str, str]:
    """Return the cleaned display name and its case-insensitive key."""
    cleaned = " ".join((name or "").split())
    if not cleaned:
        raise ValueError("El nombre del ejercicio no puede estar vacío.")
    return cleaned, cleaned.lower()


def _is_empty(value) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def _parse_weight(weight) -> float:
    if isinstance(weight, str):
        text = weight.strip().replace(",", ".")
        try:
            value = float(text)
        except ValueError as error:
            raise ValueError("El peso debe ser un número.") from error
    else:
        try:
            value = float(weight)
        except (TypeError, ValueError) as error:
            raise ValueError("El peso debe ser un número.") from error

    if not math.isfinite(value) or value < 0:
        raise ValueError("El peso debe ser un número mayor o igual a 0.")
    return value


def _parse_positive_int(value, message: str) -> int:
    if isinstance(value, str):
        try:
            number = int(value.strip())
        except ValueError as error:
            raise ValueError(message) from error
    elif isinstance(value, bool):
        raise ValueError(message)
    elif isinstance(value, int):
        number = value
    elif isinstance(value, float):
        if not value.is_integer():
            raise ValueError(message)
        number = int(value)
    else:
        raise ValueError(message)

    if number <= 0:
        raise ValueError(message)
    return number
