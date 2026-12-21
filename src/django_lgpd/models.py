from collections.abc import Iterable
from typing import Any, NoReturn

from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from django_lgpd.bases import LegalBasis, SensitiveBasis
from django_lgpd.exceptions import AppendOnlyError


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


def _refuse(change: str) -> NoReturn:
    raise AppendOnlyError(f"Audit events cannot be {change}. See docs/adr/0007.")


class AuditEventQuerySet(models.QuerySet["AuditEvent"]):
    """Refuses the bulk operations that change or delete rows. ``create()`` still works."""

    def update(self, **kwargs: Any) -> NoReturn:
        _refuse("changed")

    def bulk_update(
        self, objs: Iterable["AuditEvent"], fields: Iterable[str], batch_size: int | None = None
    ) -> NoReturn:
        _refuse("changed")

    def delete(self) -> NoReturn:
        _refuse("deleted")


class AuditEvent(models.Model):
    """One action of the package: what was done, when, by whom and on what. See docs/adr/0007.

    It names models and fields, never the values of personal data. Events are only added:
    changing or deleting one through the ORM raises ``AppendOnlyError``.
    """

    created_at = models.DateTimeField(_("created at"), default=timezone.now, editable=False)
    action = models.CharField(_("action"), max_length=50)
    # Primary keys as text, without a database constraint, so that the event outlives the rows.
    actor = models.CharField(_("actor"), max_length=255, blank=True)  # Empty: the package.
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

    def save(self, *args: Any, **kwargs: Any) -> None:
        if not self._state.adding:
            _refuse("changed")
        # Never an UPDATE, even for a new instance given the primary key of an existing event.
        kwargs["force_insert"] = True
        super().save(*args, **kwargs)

    def delete(self, *args: Any, **kwargs: Any) -> NoReturn:
        _refuse("deleted")
