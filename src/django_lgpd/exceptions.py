"""Exceptions raised by django_lgpd."""


class AppendOnlyError(Exception):
    """A record that can only be added to was about to be changed or deleted."""
