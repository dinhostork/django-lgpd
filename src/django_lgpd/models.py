from collections.abc import Iterable
from typing import Any, NoReturn, TypeVar

from django.db import models
from django.http import HttpRequest
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from django_lgpd import reports, subject_requests
from django_lgpd.bases import LegalBasis, SensitiveBasis
from django_lgpd.exceptions import AppendOnlyError

_M = TypeVar("_M", bound=models.Model)


class Purpose(models.Model):
    """A purpose registered in the code, kept after it leaves the code. See docs/adr/0005.

    ``migrate`` writes this table. Change the purposes in ``lgpd.py``, not here.
    """

    key = models.CharField(_("key"), max_length=100, unique=True)
    name = models.CharField(_("name"), max_length=200)
    basis = models.CharField(_("legal basis"), max_length=30, choices=LegalBasis.choices)
    sensitive_basis = models.CharField(
        _("legal basis for sensitive data"),
        max_length=30,
        choices=SensitiveBasis.choices,
        blank=True,
    )
    fields = models.JSONField(_("fields"), default=list)
    active = models.BooleanField(_("active"), default=True)
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        ordering = ("key",)
        verbose_name = _("purpose")
        verbose_name_plural = _("purposes")

    def __str__(self) -> str:
        return self.name


def _refuse(model: type[models.Model], change: str) -> NoReturn:
    plural = str(model._meta.verbose_name_plural)
    raise AppendOnlyError(f"{plural[:1].upper()}{plural[1:]} cannot be {change}, only added.")


class AppendOnlyQuerySet(models.QuerySet[_M]):
    """Refuses the bulk operations that change or delete rows. ``create()`` still works.

    ``QuerySet.delete()`` does not call ``Model.delete()``, so the model alone is not enough.
    """

    def update(self, **kwargs: Any) -> NoReturn:
        _refuse(self.model, "changed")

    def bulk_update(
        self, objs: Iterable[_M], fields: Iterable[str], batch_size: int | None = None
    ) -> NoReturn:
        _refuse(self.model, "changed")

    def delete(self) -> NoReturn:
        _refuse(self.model, "deleted")


class AppendOnlyModel(models.Model):
    """A model whose rows are only added. Changing or deleting one raises ``AppendOnlyError``.

    Raw SQL can still change rows. See docs/adr/0003 and docs/adr/0007.
    """

    class Meta:
        abstract = True

    def save(self, *args: Any, **kwargs: Any) -> None:
        if not self._state.adding:
            _refuse(type(self), "changed")
        # Never an UPDATE, even for a new instance given the primary key of an existing row.
        kwargs["force_insert"] = True
        super().save(*args, **kwargs)

    def delete(self, *args: Any, **kwargs: Any) -> NoReturn:
        _refuse(type(self), "deleted")


class AuditEventQuerySet(AppendOnlyQuerySet["AuditEvent"]):
    pass


class AuditEvent(AppendOnlyModel):
    """One action of the package: what was done, when, by whom and on what. See docs/adr/0007.

    It names models and fields, never the values of personal data.
    """

    created_at = models.DateTimeField(_("created at"), default=timezone.now, editable=False)
    action = models.CharField(_("action"), max_length=50)
    # Primary keys as text, without a database constraint, so that the event outlives the rows.
    actor = models.CharField(_("actor"), max_length=255, blank=True)  # Empty: no user known.
    subject = models.CharField(_("data subject"), max_length=255, blank=True)
    model = models.CharField(_("model"), max_length=200, blank=True)  # As "app_label.Model".
    object_id = models.CharField(_("object id"), max_length=255, blank=True)
    fields = models.JSONField(_("fields"), default=list, blank=True)  # "app_label.Model.field"
    details = models.JSONField(_("details"), default=dict, blank=True)

    objects = AuditEventQuerySet.as_manager()

    class Meta:
        ordering = ("created_at", "id")
        indexes = (
            models.Index(fields=("subject", "created_at"), name="lgpd_audit_subject_idx"),
            models.Index(fields=("model", "object_id"), name="lgpd_audit_object_idx"),
        )
        verbose_name = _("audit event")
        verbose_name_plural = _("audit events")

    def __str__(self) -> str:
        return " ".join(part for part in (self.action, self.model, self.object_id) if part)


class ConsentRecordQuerySet(AppendOnlyQuerySet["ConsentRecord"]):
    pass


class ConsentRecord(AppendOnlyModel):
    """One grant or revocation of consent. The latest record gives the state. See docs/adr/0003.

    Write it with ``django_lgpd.consent``, which also writes the audit event.
    """

    class Action(models.TextChoices):
        GRANTED = "granted", _("granted")
        REVOKED = "revoked", _("revoked")

    created_at = models.DateTimeField(_("created at"), default=timezone.now, editable=False)
    action = models.CharField(_("action"), max_length=10, choices=Action.choices)
    # The key, not a foreign key: the record outlives the purpose. See docs/adr/0005.
    purpose = models.CharField(_("purpose"), max_length=100)
    # The primary key as text, without a database constraint: the proof outlives the person.
    subject = models.CharField(_("data subject"), max_length=255)
    text_version = models.CharField(_("text version"), max_length=50, blank=True)
    text_digest = models.CharField(_("SHA-256 of the text"), max_length=64, blank=True)
    # Only when the caller passes the request.
    ip_address = models.GenericIPAddressField(_("IP address"), null=True, blank=True)
    user_agent = models.TextField(_("user agent"), blank=True)

    objects = ConsentRecordQuerySet.as_manager()

    class Meta:
        ordering = ("created_at", "id")
        indexes = (
            models.Index(
                fields=("subject", "purpose", "created_at"), name="lgpd_consent_subject_idx"
            ),
        )
        verbose_name = _("consent record")
        verbose_name_plural = _("consent records")

    def __str__(self) -> str:
        return f"{self.action} {self.purpose} {self.subject}"


class SubjectRequest(models.Model):
    """A request from a data subject, with its due date. See docs/adr/0008.

    Open it with ``subject_requests.open()``, which also writes the audit event.
    """

    class Status(models.TextChoices):
        OPEN = "open", _("open")
        REFUSED = "refused", _("refused")
        FULFILLED = "fulfilled", _("fulfilled")

    created_at = models.DateTimeField(_("created at"), default=timezone.now, editable=False)
    # When the data subject made the request, which may be before it was registered here.
    received_at = models.DateTimeField(_("received at"), default=timezone.now)
    kind = models.CharField(_("kind"), max_length=30, choices=subject_requests.RequestKind.choices)
    status = models.CharField(
        _("status"), max_length=10, choices=Status.choices, default=Status.OPEN
    )
    # The primary key as text, without a database constraint: the request outlives the person.
    subject = models.CharField(_("data subject"), max_length=255)
    # The legal representative, who may have no account. Empty: the data subject.
    requested_by = models.TextField(_("requested by"), blank=True)
    # Both are set when the request is opened. A change in the settings does not move them.
    due_at = models.DateTimeField(_("due at"))
    deadline_source = models.CharField(_("source of the deadline"), max_length=100)
    closed_at = models.DateTimeField(_("closed at"), null=True, blank=True)
    refusal_reason = models.TextField(_("reason for the refusal"), blank=True)

    class Meta:
        ordering = ("due_at", "id")
        indexes = (
            models.Index(fields=("status", "due_at"), name="lgpd_request_due_idx"),
            models.Index(fields=("subject",), name="lgpd_request_subject_idx"),
        )
        verbose_name = _("data subject request")
        verbose_name_plural = _("data subject requests")

    def __str__(self) -> str:
        return f"{self.kind} {self.subject} {self.status}"

    def refuse(self, reason: str, *, request: HttpRequest | None = None) -> None:
        """Close the request without fulfilling it, and store the reason (art. 18, § 4).

        Sending the reason to the data subject is up to the project. Raise
        ``RequestClosedError`` if the request is no longer open.
        """
        subject_requests._refuse(self, reason, request)

    def fulfil(self, *, request: HttpRequest | None = None) -> reports.AccessReport:
        """Close an access request, and return the statement to deliver to the data subject.

        The report is not stored. Deliver it in the same transaction, so that the request stays
        open if the delivery fails::

            with transaction.atomic():
                send(subject_request.fulfil(request=request))

        Raise ``RequestClosedError`` if the request is no longer open.
        """
        return subject_requests._fulfil(self, request)
