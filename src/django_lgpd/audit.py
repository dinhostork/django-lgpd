"""The audit trail: one event for each action of the package. See docs/adr/0007.

``record()`` is internal in 0.1: only the package writes events. Read them with
``django_lgpd.models.AuditEvent.objects``.
"""

from collections.abc import Collection, Mapping
from enum import StrEnum
from typing import Any

from django.apps import apps as global_apps
from django.apps.registry import Apps
from django.db import DEFAULT_DB_ALIAS, models, transaction


class Action(StrEnum):
    """The value stored in ``AuditEvent.action``. Stored values never change."""

    PURPOSE_CREATED = "purpose.created"
    PURPOSE_CHANGED = "purpose.changed"
    PURPOSE_DEACTIVATED = "purpose.deactivated"
    PURPOSE_REACTIVATED = "purpose.reactivated"
    CONSENT_GRANTED = "consent.granted"
    CONSENT_REVOKED = "consent.revoked"
    REQUEST_OPENED = "request.opened"
    REQUEST_REFUSED = "request.refused"
    REQUEST_FULFILLED = "request.fulfilled"


def record(
    action: Action,
    *,
    actor: models.Model | None = None,
    subject: models.Model | str | None = None,
    model: str = "",
    object_id: str = "",
    fields: Collection[str] = (),
    details: Mapping[str, Any] | None = None,
    using: str = DEFAULT_DB_ALIAS,
    apps: Apps = global_apps,
) -> Any:
    """Write one event, in the transaction of the action it records.

    ``actor`` and ``subject`` are stored by primary key. ``subject`` may be the key itself, as text.
    ``details`` must not hold the values of personal data, only names and metadata. ``apps`` is
    the state of the migrations when called after ``migrate``.
    """
    if not isinstance(action, Action):
        raise TypeError(f"action must be an Action, not {action!r}.")
    # Outside a transaction, the action could be saved and the event lost, or the reverse.
    if not transaction.get_connection(using).in_atomic_block:
        raise transaction.TransactionManagementError(
            "An audit event must be written in the transaction of the action it records."
        )
    event_model: Any = apps.get_model("lgpd_django", "AuditEvent")
    return event_model._default_manager.db_manager(using).create(
        action=action.value,
        actor="" if actor is None else str(actor.pk),
        subject=str(subject.pk) if isinstance(subject, models.Model) else subject or "",
        model=model,
        object_id=object_id,
        fields=sorted(fields),
        details=dict(details or {}),
    )
