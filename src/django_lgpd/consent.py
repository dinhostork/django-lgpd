"""Consent and its revocation, stored as records that are only added. See docs/adr/0003."""

import hashlib
import ipaddress
from typing import TYPE_CHECKING, Any

from django.db import models, router, transaction
from django.dispatch import Signal
from django.http import HttpRequest

from django_lgpd import audit, purposes, signals
from django_lgpd.personal_data import _subject_pk

if TYPE_CHECKING:
    from django_lgpd.models import ConsentRecord


def grant(
    subject: models.Model,
    purpose: str,
    *,
    text_version: str,
    request: HttpRequest | None = None,
) -> "ConsentRecord":
    """Record that the data subject consented to a purpose, after reading a version of its text.

    Pass ``request`` to store the IP address and user agent. The IP address is
    ``REMOTE_ADDR``: behind a proxy, the project must set it from the trusted header.
    """
    from django_lgpd.models import ConsentRecord

    definition = purposes.get(purpose)
    if not definition.uses_consent:
        raise ValueError(
            f"{definition} is not based on consent: its basis is {definition.basis.value!r}."
        )
    text = definition.text(text_version)
    return _write(
        subject,
        purpose,
        ConsentRecord.Action.GRANTED,
        request,
        text_version=text_version,
        text_digest=hashlib.sha256(text.encode()).hexdigest(),
    )


def revoke(
    subject: models.Model, purpose: str, *, request: HttpRequest | None = None
) -> "ConsentRecord":
    """Record that the data subject revoked consent to a purpose (art. 8, § 5).

    It is recorded even without an active consent, and for a purpose that has left the code,
    as long as the ``Purpose`` table has it. Revoking erases nothing: receivers of
    ``consent_revoked`` decide what follows.
    """
    from django_lgpd.models import ConsentRecord, Purpose

    registered = {definition.key for definition in purposes.registered()}
    if purpose not in registered and not Purpose.objects.filter(key=purpose).exists():
        raise LookupError(f"The purpose {purpose!r} is not registered.")
    return _write(subject, purpose, ConsentRecord.Action.REVOKED, request)


def has(subject: models.Model, purpose: str) -> bool:
    """Return whether the latest record of the data subject for a purpose is a grant."""
    from django_lgpd.models import ConsentRecord

    purposes.get(purpose)
    latest = (
        ConsentRecord.objects.filter(subject=str(_subject_pk(subject)), purpose=purpose)
        .order_by("-created_at", "-id")
        .values_list("action", flat=True)
        .first()
    )
    return latest == ConsentRecord.Action.GRANTED


def _write(
    subject: models.Model,
    purpose: str,
    action: str,
    request: HttpRequest | None,
    **values: str,
) -> "ConsentRecord":
    from django_lgpd.models import ConsentRecord

    subject_pk = _subject_pk(subject)
    ip_address, user_agent = _client(request)
    using = router.db_for_write(ConsentRecord)
    granted = action == ConsentRecord.Action.GRANTED
    signal: Signal = signals.consent_granted if granted else signals.consent_revoked
    with transaction.atomic(using=using):
        record = ConsentRecord.objects.db_manager(using).create(
            action=action,
            purpose=purpose,
            subject=str(subject_pk),
            ip_address=ip_address,
            user_agent=user_agent,
            **values,
        )
        audit.record(
            audit.Action.CONSENT_GRANTED if granted else audit.Action.CONSENT_REVOKED,
            actor=_user(request),
            subject=subject,
            model="lgpd_django.ConsentRecord",
            object_id=str(record.pk),
            details={"purpose": purpose, "text_version": record.text_version},
            using=using,
        )
        transaction.on_commit(
            lambda: signal.send(sender=ConsentRecord, record=record, subject=subject),
            using=using,
        )
    return record


def _client(request: HttpRequest | None) -> tuple[str | None, str]:
    if request is None:
        return None, ""
    try:
        ip_address = str(ipaddress.ip_address(request.META.get("REMOTE_ADDR", "")))
    except ValueError:
        ip_address = None
    return ip_address, request.META.get("HTTP_USER_AGENT", "")


def _user(request: HttpRequest | None) -> Any:
    user = getattr(request, "user", None)
    return user if user is not None and user.is_authenticated else None
