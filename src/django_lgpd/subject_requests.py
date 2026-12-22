"""Requests from data subjects, each with a due date. See docs/adr/0008."""

from datetime import datetime, timedelta
from typing import TYPE_CHECKING

from django.conf import settings
from django.db import models, router, transaction
from django.http import HttpRequest
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from django_lgpd import audit, conf
from django_lgpd.consent import _user
from django_lgpd.exceptions import RequestClosedError
from django_lgpd.personal_data import _subject_pk

if TYPE_CHECKING:
    from django_lgpd.models import SubjectRequest


class RequestKind(models.TextChoices):
    """What the data subject asks for. The values are stored in the database."""

    ACCESS = "access", _("access to data (art. 18, II)")
    ERASURE = "erasure", _("erasure (art. 18, VI)")


def open(
    subject: models.Model,
    kind: RequestKind | str,
    *,
    requested_by: str = "",
    received_at: datetime | None = None,
    request: HttpRequest | None = None,
) -> "SubjectRequest":
    """Register a request from a data subject, with the date by which it must be answered.

    ``requested_by`` names the legal representative who made the request, if any (art. 18, § 3).
    The project checks that they may represent the person.

    The deadline counts from ``received_at``, which is now by default. Pass it for a request that
    arrived earlier, such as by email. ``request`` only tells the audit trail who registered it.
    """
    from django_lgpd.models import SubjectRequest

    subject_pk = _subject_pk(subject)
    kind = RequestKind(kind)
    now = timezone.now()
    if received_at is None:
        received_at = now
    elif timezone.is_naive(received_at) == settings.USE_TZ:
        raise ValueError("received_at must be aware if USE_TZ is True, and naive if it is False.")
    elif received_at > now:
        raise ValueError("received_at cannot be in the future.")
    days, source = _deadline(kind)
    using = router.db_for_write(SubjectRequest)
    with transaction.atomic(using=using):
        subject_request = SubjectRequest.objects.db_manager(using).create(
            created_at=now,
            received_at=received_at,
            kind=kind,
            subject=str(subject_pk),
            requested_by=requested_by.strip(),
            due_at=received_at + timedelta(days=days),
            deadline_source=source,
        )
        _record(
            audit.Action.REQUEST_OPENED,
            subject_request,
            request,
            using,
            due_at=subject_request.due_at.isoformat(),
            deadline_source=source,
        )
    return subject_request


def overdue() -> "models.QuerySet[SubjectRequest]":
    """Return the open requests past their due date, the oldest due date first."""
    from django_lgpd.models import SubjectRequest

    return SubjectRequest.objects.filter(
        status=SubjectRequest.Status.OPEN, due_at__lt=timezone.now()
    )


def _deadline(kind: RequestKind) -> tuple[int, str]:
    """Return the days to answer a request, and where that number comes from."""
    if kind == RequestKind.ACCESS:
        if conf.is_small_agent():
            return 30, "art. 19, II; Res. CD/ANPD 2/2022, art. 14, III"
        return 15, "art. 19, II"
    # Neither the law nor the ANPD sets a deadline for the other rights (art. 18, § 5).
    return conf.get_request_deadline_days(), "project policy"


def _refuse(subject_request: "SubjectRequest", reason: str, request: HttpRequest | None) -> None:
    """Do the work of ``SubjectRequest.refuse()``."""
    from django_lgpd.models import SubjectRequest

    values = {
        "status": SubjectRequest.Status.REFUSED,
        "closed_at": timezone.now(),
        "refusal_reason": reason.strip(),
    }
    if not values["refusal_reason"]:
        raise ValueError("A reason is required to refuse a request (art. 18, § 4).")
    using = router.db_for_write(SubjectRequest, instance=subject_request)
    with transaction.atomic(using=using):
        # The filter on the status decides between two refusals at the same time.
        refused = (
            SubjectRequest.objects.db_manager(using)
            .filter(pk=subject_request.pk, status=SubjectRequest.Status.OPEN)
            .update(**values)
        )
        if not refused:
            raise RequestClosedError(f"The request {subject_request.pk} is not open.")
        _record(audit.Action.REQUEST_REFUSED, subject_request, request, using)
    for name, value in values.items():
        setattr(subject_request, name, value)


def _record(
    action: audit.Action,
    subject_request: "SubjectRequest",
    request: HttpRequest | None,
    using: str,
    **details: str,
) -> None:
    # Neither the representative nor the reason: both may hold personal data.
    audit.record(
        action,
        actor=_user(request),
        subject=subject_request.subject,
        model="lgpd_django.SubjectRequest",
        object_id=str(subject_request.pk),
        details={"kind": str(subject_request.kind), **details},
        using=using,
    )
