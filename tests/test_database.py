"""Check the database that CI asks for, and the migrations."""

import os

import pytest
from django.contrib.contenttypes.models import ContentType
from django.core.management import call_command
from django.db import connection


@pytest.mark.django_db
def test_suite_uses_the_requested_database() -> None:
    assert connection.vendor == os.environ.get("TEST_DATABASE", "sqlite")
    assert ContentType.objects.exists()


@pytest.mark.django_db
def test_no_migration_is_missing() -> None:
    call_command("makemigrations", check=True, dry_run=True)
