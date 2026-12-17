"""Helpers for the test suite of a project."""

from django_lgpd.checks import unclassified_fields


def assert_all_fields_classified() -> None:
    """Fail if a declared model has a field that ``manage.py check`` reports as ``lgpd.E001``."""
    errors = unclassified_fields()
    if errors:
        raise AssertionError("\n".join(map(str, errors)))
