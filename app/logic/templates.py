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
