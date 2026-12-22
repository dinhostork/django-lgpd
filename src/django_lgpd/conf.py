from typing import Any

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

# Every key the LGPD setting accepts, with its default value.
DEFAULTS: dict[str, Any] = {
    # The model that represents the data subject, as "app_label.ModelName".
    "SUBJECT_MODEL": None,  # None means AUTH_USER_MODEL.
    # Whether the controller is a small agent under Res. CD/ANPD 2/2022. See docs/adr/0006.
    "SMALL_AGENT": False,
    # Days to answer a request for which the law sets no deadline. See docs/adr/0008.
    "REQUEST_DEADLINE_DAYS": 15,
}


def get_config() -> dict[str, Any]:
    """Return the ``LGPD`` setting merged with the defaults.

    Raise ``ImproperlyConfigured`` if it is not a dictionary, has an unknown key, or has a value
    of the wrong type.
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
    if not isinstance(config.get("SMALL_AGENT", False), bool):
        raise ImproperlyConfigured(
            f"LGPD['SMALL_AGENT'] must be True or False, not {config['SMALL_AGENT']!r}."
        )
    days = config.get("REQUEST_DEADLINE_DAYS", 1)
    if not isinstance(days, int) or isinstance(days, bool) or days < 1:
        raise ImproperlyConfigured(
            f"LGPD['REQUEST_DEADLINE_DAYS'] must be a positive integer, not {days!r}."
        )
    return {**DEFAULTS, **config}


def get_subject_label() -> Any:
    return get_config()["SUBJECT_MODEL"] or settings.AUTH_USER_MODEL


def is_small_agent() -> bool:
    small_agent: bool = get_config()["SMALL_AGENT"]
    return small_agent


def get_request_deadline_days() -> int:
    days: int = get_config()["REQUEST_DEADLINE_DAYS"]
    return days
