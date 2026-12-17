from django.apps import AppConfig
from django.core import checks

from django_lgpd import conf, personal_data
from django_lgpd.checks import check_personal_data


class DjangoLgpdConfig(AppConfig):
    name = "django_lgpd"
    label = "lgpd_django"
    verbose_name = "LGPD"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self) -> None:
        # An invalid setting or declaration must stop Django from starting.
        conf.get_config()
        personal_data.load()
        checks.register(check_personal_data, "lgpd")
