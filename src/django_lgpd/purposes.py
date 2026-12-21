"""The purposes of processing, each with its legal basis. See docs/adr/0005."""

import re
import sys
from collections.abc import Collection
from dataclasses import dataclass
from typing import Any, TextIO

from django.apps import apps as global_apps
from django.apps.registry import Apps
from django.core.exceptions import ImproperlyConfigured
from django.db import DEFAULT_DB_ALIAS, router, transaction

from django_lgpd import audit as audit_trail
from django_lgpd.bases import LegalBasis, SensitiveBasis

KEY = re.compile(r"[-a-zA-Z0-9_]{1,100}")
FIELD = re.compile(r"[^.\s]+\.[^.\s]+\.[^.\s]+")
NAME_LENGTH = 200


@dataclass(frozen=True)
class Definition:
    """A purpose as the code registers it. The ``Purpose`` table mirrors it."""

    key: str
    name: str
    basis: LegalBasis
    fields: tuple[str, ...]  # As "app_label.Model.field", sorted.
    sensitive_basis: SensitiveBasis | None = None  # Required if a field is sensitive.

    def __str__(self) -> str:
        return f"Purpose {self.key!r}"


_registry: dict[str, Definition] = {}


def register(
    key: str,
    *,
    name: str,
    basis: LegalBasis,
    fields: Collection[str],
    sensitive_basis: SensitiveBasis | None = None,
) -> None:
    """Register a purpose, the legal basis for it, and the personal fields it uses.

    A purpose that uses a sensitive field also needs a basis from art. 11 in ``sensitive_basis``.
    """
    if not isinstance(key, str) or not KEY.fullmatch(key):
        raise ImproperlyConfigured(
            "The key of a purpose must have 1 to 100 letters, digits, hyphens or underscores, "
            f"not {key!r}."
        )
    if key in _registry:
        raise ImproperlyConfigured(f"The purpose {key!r} is already registered.")
    if not isinstance(name, str) or not name.strip() or len(name) > NAME_LENGTH:
        raise ImproperlyConfigured(
            f"Purpose {key!r}: name must be a text of 1 to {NAME_LENGTH} characters."
        )
    if not isinstance(basis, LegalBasis):
        raise ImproperlyConfigured(
            f"Purpose {key!r}: basis must be a LegalBasis, such as LegalBasis.CONSENT, "
            f"not {basis!r}."
        )
    if sensitive_basis is not None and not isinstance(sensitive_basis, SensitiveBasis):
        raise ImproperlyConfigured(
            f"Purpose {key!r}: sensitive_basis must be a SensitiveBasis, such as "
            f"SensitiveBasis.CONSENT, or None, not {sensitive_basis!r}."
        )
    # Art. 8, § 4: a purpose is specific, so it names its fields.
    if isinstance(fields, str) or not isinstance(fields, (list, tuple, set, frozenset)):
        raise ImproperlyConfigured(f"Purpose {key!r}: fields must be a list of field names.")
    if not fields:
        raise ImproperlyConfigured(f"Purpose {key!r}: fields must name at least one field.")
    for field in fields:
        if not isinstance(field, str) or not FIELD.fullmatch(field):
            raise ImproperlyConfigured(
                f"Purpose {key!r}: {field!r} must have the form 'app_label.Model.field'."
            )
    _registry[key] = Definition(key, name, basis, tuple(sorted(set(fields))), sensitive_basis)


def get(key: str) -> Definition:
    """Return a registered purpose. Raise ``LookupError`` if there is none with this key."""
    try:
        return _registry[key]
    except KeyError:
        raise LookupError(f"The purpose {key!r} is not registered.") from None


def registered() -> tuple[Definition, ...]:
    """Return every registered purpose, in the order of registration."""
    return tuple(_registry.values())


def sync(
    *,
    using: str = DEFAULT_DB_ALIAS,
    apps: Apps = global_apps,
    verbosity: int = 1,
    stdout: TextIO | None = None,
    **kwargs: Any,
) -> None:
    """Mirror the registered purposes in the ``Purpose`` table. Django calls it after migrate.

    A purpose that is no longer registered is marked inactive, never deleted. Each row created
    or changed gets an ``AuditEvent`` in the same transaction, with the old and new values.
    """
    try:
        model: Any = apps.get_model("lgpd_django", "Purpose")
        event_model: Any = apps.get_model("lgpd_django", "AuditEvent")
    except LookupError:  # The migrations that create the tables have not run.
        return
    # No change without its audit event, so both tables must be in this database.
    if not (
        router.allow_migrate_model(using, model) and router.allow_migrate_model(using, event_model)
    ):
        return
    manager = model._default_manager.db_manager(using)
    created = updated = deactivated = 0

    def audit(action: audit_trail.Action, key: str, old: Any, new: Any) -> None:
        audit_trail.record(
            action,
            model="lgpd_django.Purpose",
            object_id=key,
            details={"old": old, "new": new},
            using=using,
            apps=apps,
        )

    with transaction.atomic(using=using):
        rows = {row.key: row for row in manager.all()}
        for definition in _registry.values():
            values = {
                "name": definition.name,
                "basis": definition.basis.value,
                "sensitive_basis": definition.sensitive_basis or "",
                "fields": list(definition.fields),
                "active": True,
            }
            row = rows.get(definition.key)
            if row is None:
                manager.create(key=definition.key, **values)
                audit(audit_trail.Action.PURPOSE_CREATED, definition.key, None, values)
                created += 1
            elif (old := _values(row)) != values:
                for name, value in values.items():
                    setattr(row, name, value)
                row.save(using=using)
                action = (
                    audit_trail.Action.PURPOSE_CHANGED
                    if old["active"]
                    else audit_trail.Action.PURPOSE_REACTIVATED
                )
                audit(action, definition.key, old, values)
                updated += 1
        for key, row in rows.items():
            if key not in _registry and row.active:
                old = _values(row)
                row.active = False
                row.save(using=using, update_fields=["active", "updated_at"])
                audit(audit_trail.Action.PURPOSE_DEACTIVATED, key, old, _values(row))
                deactivated += 1
    if verbosity >= 1 and (created or updated or deactivated):
        (stdout or sys.stdout).write(
            f"Purposes: {created} created, {updated} updated, {deactivated} deactivated.\n"
        )


def _values(row: Any) -> dict[str, Any]:
    """The columns of a ``Purpose`` row that come from the code."""
    return {
        "name": row.name,
        "basis": row.basis,
        "sensitive_basis": row.sensitive_basis,
        "fields": list(row.fields),
        "active": row.active,
    }
