from collections.abc import Callable, Iterator

import pytest
from django.apps import apps
from django.db import models
from django.test.utils import isolate_apps
from school.models import Enrollment

from django_lgpd import personal_data, purposes

LoadOnly = Callable[..., None]


@pytest.fixture
def registry(monkeypatch: pytest.MonkeyPatch) -> None:
    """Let a test change the declarations, where Enrollment is not declared, and the purposes.

    Undo it at the end.
    """
    registered = dict(personal_data._registered)
    del registered[Enrollment]
    monkeypatch.setattr(personal_data, "_declared", dict(personal_data._declared))
    monkeypatch.setattr(personal_data, "_registered", registered)
    monkeypatch.setattr(purposes, "_registry", dict(purposes._registry))


@pytest.fixture
def load_only(registry: None, monkeypatch: pytest.MonkeyPatch) -> Iterator[LoadOnly]:
    """Let a test define models, and load them as if they were the only ones in the project."""

    def load(*found: type[models.Model]) -> None:
        monkeypatch.setattr(apps, "get_models", lambda: list(found))
        personal_data.load()

    with isolate_apps("school"):
        yield load
