from datetime import date


ROLE_ACCESS = {
    "claims_officer": {"shared", "claims_officer"},
    "claims_reviewer": {
        "shared",
        "claims_officer",
        "claims_reviewer",
    },
}


def allowed_access_levels(role: str | None) -> set[str]:
    """
    Return access levels permitted for a trusted role.

    Unknown or missing roles receive no access.
    """
    return ROLE_ACCESS.get(role, set())


def build_filters(
    role: str | None,
    source_types: list[str] | None = None,
    department: str | None = None,
    version: str | None = None,
    effective_date: str | None = None,
) -> dict:
    """
    Build a validated filter specification.
    """
    if role not in ROLE_ACCESS:
        raise PermissionError("Missing or unauthorized role")

    if effective_date is not None:
        date.fromisoformat(effective_date)

    return {
        "access_levels": sorted(allowed_access_levels(role)),
        "source_types": source_types,
        "department": department,
        "version": version,
        "effective_date": effective_date,
    }


def metadata_matches(metadata: dict, filters: dict) -> bool:
    """
    Check whether document metadata satisfies all filters.
    """

    if metadata.get("access_level") not in filters["access_levels"]:
        return False

    source_types = filters.get("source_types")

    if source_types is not None:
        if metadata.get("source_type") not in source_types:
            return False

    department = filters.get("department")

    if department is not None:
        if metadata.get("department") != department:
            return False

    version = filters.get("version")

    if version is not None:
        if metadata.get("version") != version:
            return False

    effective_date = filters.get("effective_date")

    if effective_date is not None:
        document_date = metadata.get("effective_date")

        if not document_date:
            return False

        try:
            if date.fromisoformat(document_date) > date.fromisoformat(
                effective_date
            ):
                return False
        except (TypeError, ValueError):
            return False

    return True