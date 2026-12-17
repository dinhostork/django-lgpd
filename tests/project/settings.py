import os

SECRET_KEY = "only-for-tests"

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django_lgpd",
    "school",
]

# PostgreSQL reads the host, user and password from PGHOST, PGUSER and PGPASSWORD.
DATABASES = {
    "default": {
        "sqlite": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"},
        "postgresql": {"ENGINE": "django.db.backends.postgresql", "NAME": "django_lgpd"},
    }[os.environ.get("TEST_DATABASE", "sqlite")]
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
ROOT_URLCONF = "urls"
USE_TZ = True
