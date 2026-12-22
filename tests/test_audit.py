from collections.abc import Callable
from typing import Any

import pytest
from django.contrib.auth.models import User
from django.db import IntegrityError, transaction
from django.db.transaction import TransactionManagementError

from django_lgpd import audit
from django_lgpd.exceptions import AppendOnlyError
from django_lgpd.models import AuditEvent


def record(**kwargs: Any) -> AuditEvent:
    arguments: dict[str, Any] = {
        "model": "lgpd_django.Purpose",
        "object_id": "newsletter",
        **kwargs,
    }
    event: AuditEvent = audit.record(audit.Action.PURPOSE_CREATED, **arguments)
    return event


@pytest.mark.django_db
def test_record() -> None:
    operator = User.objects.create(username="operator")
    person = User.objects.create(username="person", email="person@example.com")

    event = record(
        actor=operator,
        subject=person,
        fields=["auth.User.username", "auth.User.email"],
        details={"count": 2},
    )

    event.refresh_from_db()
    assert (
        event.action,
        event.actor,
        event.subject,
        event.model,
        event.object_id,
        event.fields,
        event.details,
    ) == (
        "purpose.created",
        str(operator.pk),
        str(person.pk),
        "lgpd_django.Purpose",
        "newsletter",
        ["auth.User.email", "auth.User.username"],
        {"count": 2},
    )
    assert event.created_at is not None
    assert str(event) == "purpose.created lgpd_django.Purpose newsletter"


@pytest.mark.django_db
def test_record_without_actor_or_subject() -> None:
    event = audit.record(audit.Action.PURPOSE_CREATED)
    assert (event.actor, event.subject, event.fields, event.details) == ("", "", [], {})
    assert str(event) == "purpose.created"


@pytest.mark.django_db
def test_action_must_be_a_member_of_action() -> None:
    before = AuditEvent.objects.count()
    with pytest.raises(TypeError, match=r"action must be an Action, not 'purpose\.created'"):
        audit.record("purpose.created")  # type: ignore[arg-type]
    assert AuditEvent.objects.count() == before


@pytest.mark.django_db
def test_event_is_rolled_back_with_the_action() -> None:
    def action_that_fails_after_its_event() -> None:
        with transaction.atomic():
            record()
            raise RuntimeError("The action failed after the event was written.")

    with pytest.raises(RuntimeError):
        action_that_fails_after_its_event()
    assert not AuditEvent.objects.filter(object_id="newsletter").exists()


@pytest.mark.django_db(transaction=True)
def test_event_outside_a_transaction() -> None:
    with pytest.raises(
        TransactionManagementError,
        match=r"An audit event must be written in the transaction of the action it records\.",
    ):
        record()
    assert not AuditEvent.objects.filter(object_id="newsletter").exists()


@pytest.mark.django_db
def test_event_has_no_column_for_values() -> None:
    # Names of models and fields, primary keys and metadata. No value of a personal field.
    assert [field.name for field in AuditEvent._meta.get_fields()] == [
        "id",
        "created_at",
        "action",
        "actor",
        "subject",
        "model",
        "object_id",
        "fields",
        "details",
    ]


# Append only

CHANGES: dict[str, Callable[[AuditEvent], object]] = {
    "save": lambda event: event.save(),
    "delete": lambda event: event.delete(),
    "queryset update": lambda event: AuditEvent.objects.filter(pk=event.pk).update(action="x"),
    "manager update": lambda event: AuditEvent.objects.update(action="x"),
    "queryset delete": lambda event: AuditEvent.objects.filter(pk=event.pk).delete(),
    "bulk_update": lambda event: AuditEvent.objects.bulk_update([event], ["action"]),
    "update_or_create": lambda event: AuditEvent.objects.update_or_create(
        pk=event.pk, defaults={"action": "x"}
    ),
}


@pytest.mark.django_db
@pytest.mark.parametrize("change", CHANGES.values(), ids=CHANGES.keys())
def test_existing_event_cannot_change(change: Callable[[AuditEvent], object]) -> None:
    event = record()
    event.action = "purpose.deactivated"

    with pytest.raises(
        AppendOnlyError, match=r"Audit events cannot be (changed|deleted), only added\."
    ):
        change(event)

    assert AuditEvent.objects.get(pk=event.pk).action == "purpose.created"


@pytest.mark.django_db
def test_new_instance_with_the_key_of_an_event_does_not_replace_it() -> None:
    event = record()
    copy = AuditEvent(pk=event.pk, action="purpose.deactivated")

    with pytest.raises(IntegrityError), transaction.atomic():
        copy.save()

    assert AuditEvent.objects.get(pk=event.pk).action == "purpose.created"


@pytest.mark.django_db
def test_events_can_be_added() -> None:
    AuditEvent.objects.create(action="purpose.created", object_id="a")
    AuditEvent(action="purpose.created", object_id="b").save()
    AuditEvent.objects.bulk_create([AuditEvent(action="purpose.created", object_id="c")])
    assert set(
        AuditEvent.objects.filter(object_id__in=["a", "b", "c"]).values_list("object_id", flat=True)
    ) == {"a", "b", "c"}
