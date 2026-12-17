from django.apps import AppConfig

from django_lgpd.conf import get_config


class DjangoLgpdConfig(AppConfig):
    name = "django_lgpd"
    label = "lgpd_django"
    verbose_name = "LGPD"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self) -> None:
        get_config()  # An invalid LGPD setting must stop Django from starting.
