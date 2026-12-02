def resolve_version(versions, weekday, day):
    """Return the latest version of ``weekday`` valid on ``day``, or None."""
    candidates = [
        version
        for version in versions
        if version["weekday"] == weekday and version["valid_from"] <= day
    ]

    if not candidates:
        return None

    return max(candidates, key=lambda version: version["valid_from"])


def version_for_session(versions, weekday, day):
    """Return the version to show when registering a session on ``day``.

    It is the version valid on that date. When the date is earlier than the
    first version of the weekday, the first version is used instead.
    """
    current = resolve_version(versions, weekday, day)
    if current is not None:
        return current

    candidates = [
        version for version in versions if version["weekday"] == weekday
    ]
    if not candidates:
        return None

    return min(candidates, key=lambda version: version["valid_from"])
