from typing import Any

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

# Every key the LGPD setting accepts, with its default value.
DEFAULTS: dict[str, Any] = {
    # The model that represents the data subject, as "app_label.ModelName".
    "SUBJECT_MODEL": None,  # None means AUTH_USER_MODEL.
}


def get_config() -> dict[str, Any]:
    """Return the ``LGPD`` setting merged with the defaults.

    Raise ``ImproperlyConfigured`` if it is not a dictionary or has an unknown key.
    """
    config = getattr(settings, "LGPD", {})
    if not isinstance(config, dict):
        raise ImproperlyConfigured(
            f"The LGPD setting must be a dictionary, not {type(config).__name__}."
        )
    unknown = [key for key in config if key not in DEFAULTS]
    if unknown:
        raise ImproperlyConfigured(
            f"Unknown key in the LGPD setting: {', '.join(map(repr, unknown))}. "
            f"Accepted keys: {', '.join(map(repr, DEFAULTS)) or 'none'}."
        )
    return {**DEFAULTS, **config}


def get_subject_label() -> Any:
    return get_config()["SUBJECT_MODEL"] or settings.AUTH_USER_MODEL
