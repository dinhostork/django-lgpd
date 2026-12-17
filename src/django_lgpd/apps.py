from django.apps import AppConfig
from django.core import checks
from django.db.models.signals import post_migrate

from django_lgpd import conf, personal_data, purposes
from django_lgpd.checks import check_personal_data, check_purposes


class DjangoLgpdConfig(AppConfig):
    name = "django_lgpd"
    label = "lgpd_django"
    verbose_name = "LGPD"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self) -> None:
        # An invalid setting or declaration must stop Django from starting.
        conf.get_config()
        personal_data.load()  # Also imports the lgpd module of each app.
        checks.register(check_personal_data, "lgpd")
        checks.register(check_purposes, "lgpd")
        post_migrate.connect(purposes.sync, sender=self)
