from django.db import models
from django.utils.translation import gettext_lazy as _

from django_lgpd.bases import LegalBasis, SensitiveBasis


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
