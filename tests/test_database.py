"""Prove that the suite runs on the database that CI asks for."""

import os

import pytest
from django.contrib.contenttypes.models import ContentType
from django.db import connection


@pytest.mark.django_db
def test_suite_uses_the_requested_database() -> None:
    assert connection.vendor == os.environ.get("TEST_DATABASE", "sqlite")
    assert ContentType.objects.exists()
