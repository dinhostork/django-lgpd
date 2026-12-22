from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from django.contrib.auth.models import AnonymousUser, User
from django.db import DatabaseError
from django.http import HttpRequest
from django.test import RequestFactory
from django.utils import timezone
from pytest_django import Settings

from django_lgpd import audit, subject_requests
from django_lgpd.exceptions import RequestClosedError
from django_lgpd.models import AuditEvent, SubjectRequest
from django_lgpd.subject_requests import RequestKind

NOW = datetime(2026, 12, 21, 15, 30, tzinfo=UTC)
LAWYER = "Beatriz Souza, lawyer"
REASON = "We do not process this data. Ask the school district."


@pytest.fixture
def person(db: None) -> User:
    return User.objects.create(username="ana", email="ana@example.com")


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> Callable[[datetime], None]:
    def set_now(value: datetime) -> None:
        monkeypatch.setattr(timezone, "now", lambda: value)

    set_now(NOW)
    return set_now


def http_request(user: Any) -> HttpRequest:
    request = RequestFactory().post("/requests/")
    request.user = user
    return request


def events(subject_request: SubjectRequest) -> list[AuditEvent]:
    return list(
        AuditEvent.objects.filter(
            model="lgpd_django.SubjectRequest", object_id=str(subject_request.pk)
        )
    )


# Open


@pytest.mark.usefixtures("clock")
@pytest.mark.parametrize(
    ("config", "kind", "days", "source"),
    [
        ({}, RequestKind.ACCESS, 15, "art. 19, II"),
        (
            {"SMALL_AGENT": True},
            RequestKind.ACCESS,
            30,
            "art. 19, II; Res. CD/ANPD 2/2022, art. 14, III",
        ),
        # The setting never moves a deadline that the law sets.
        ({"REQUEST_DEADLINE_DAYS": 60}, RequestKind.ACCESS, 15, "art. 19, II"),
        ({}, RequestKind.ERASURE, 15, "project policy"),
        ({"REQUEST_DEADLINE_DAYS": 7}, RequestKind.ERASURE, 7, "project policy"),
        (
            {"REQUEST_DEADLINE_DAYS": 7, "SMALL_AGENT": True},
            RequestKind.ERASURE,
            7,
            "project policy",
        ),
    ],
)
def test_deadline(
    person: User, settings: Settings, config: dict[str, Any], kind: str, days: int, source: str
) -> None:
    settings.LGPD = config

    subject_request = subject_requests.open(person, kind)

    subject_request.refresh_from_db()
    assert subject_request.due_at == NOW + timedelta(days=days)
    assert subject_request.deadline_source == source


@pytest.mark.usefixtures("clock")
def test_open(person: User) -> None:
    subject_request = subject_requests.open(person, "access")

    subject_request.refresh_from_db()
    assert subject_request.kind == RequestKind.ACCESS
    assert subject_request.status == "open"
    assert subject_request.subject == str(person.pk)
    assert subject_request.requested_by == ""
    assert subject_request.created_at == subject_request.received_at == NOW
    assert subject_request.closed_at is None
    assert str(subject_request) == f"access {person.pk} open"


def test_request_made_by_a_representative(person: User) -> None:
    subject_request = subject_requests.open(person, "erasure", requested_by=f" {LAWYER} ")

    subject_request.refresh_from_db()
    assert subject_request.requested_by == LAWYER
    assert subject_request.subject == str(person.pk)


@pytest.mark.usefixtures("clock")
def test_deadline_counts_from_the_date_of_the_request(person: User) -> None:
    received_at = NOW - timedelta(days=3)

    subject_request = subject_requests.open(person, "access", received_at=received_at)

    subject_request.refresh_from_db()
    assert subject_request.received_at == received_at
    assert subject_request.created_at == NOW
    assert subject_request.due_at == received_at + timedelta(days=15)


@pytest.mark.usefixtures("clock")
@pytest.mark.parametrize(
    ("received_at", "message"),
    [
        (NOW + timedelta(seconds=1), r"received_at cannot be in the future\."),
        (NOW.replace(tzinfo=None), r"received_at must be aware if USE_TZ is True"),
    ],
)
def test_invalid_received_at(person: User, received_at: datetime, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        subject_requests.open(person, "access", received_at=received_at)
    assert not SubjectRequest.objects.exists()


def test_project_without_time_zones(person: User, settings: Settings) -> None:
    settings.USE_TZ = False
    received_at = datetime(2026, 12, 1, 9)

    subject_request = subject_requests.open(person, "access", received_at=received_at)

    assert subject_request.due_at == datetime(2026, 12, 16, 9)
    with pytest.raises(ValueError, match="received_at must be aware if USE_TZ is True"):
        subject_requests.open(person, "access", received_at=NOW)


def test_change_in_settings_does_not_move_an_open_request(person: User, settings: Settings) -> None:
    subject_request = subject_requests.open(person, "erasure")
    due_at = subject_request.due_at

    settings.LGPD = {"REQUEST_DEADLINE_DAYS": 90}

    subject_request.refresh_from_db()
    assert subject_request.due_at == due_at


def test_unknown_kind(person: User) -> None:
    with pytest.raises(ValueError, match="'unknown' is not a valid RequestKind"):
        subject_requests.open(person, "unknown")
    assert not SubjectRequest.objects.exists()


@pytest.mark.django_db
def test_subject_must_be_a_saved_data_subject() -> None:
    with pytest.raises(TypeError, match=r"Expected an instance of auth\.User"):
        subject_requests.open(AnonymousUser(), "access")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="The person has no primary key"):
        subject_requests.open(User(username="new"), "access")
    assert not SubjectRequest.objects.exists()


def test_request_outlives_the_person(person: User) -> None:
    subject_request = subject_requests.open(person, "access")
    key = str(person.pk)
    person.delete()

    subject_request.refuse(REASON)

    subject_request.refresh_from_db()
    assert (subject_request.subject, subject_request.status) == (key, "refused")
    assert [event.subject for event in events(subject_request)] == [key, key]


# Overdue


def test_overdue(person: User, clock: Callable[[datetime], None]) -> None:
    later = subject_requests.open(person, "access", received_at=NOW - timedelta(days=1))
    first = subject_requests.open(person, "access", received_at=NOW - timedelta(days=2))
    refused = subject_requests.open(person, "access", received_at=NOW - timedelta(days=2))
    refused.refuse(REASON)
    subject_requests.open(person, "access")

    # Not yet overdue at the exact time it is due.
    clock(first.due_at)
    assert list(subject_requests.overdue()) == []

    clock(later.due_at + timedelta(seconds=1))
    assert list(subject_requests.overdue()) == [first, later]


# Refuse


def test_refuse(person: User, clock: Callable[[datetime], None]) -> None:
    subject_request = subject_requests.open(person, "access")
    clock(NOW + timedelta(days=2))

    subject_request.refuse(f" {REASON}\n")

    for _ in range(2):  # The instance, and then the row.
        assert subject_request.status == "refused"
        assert subject_request.refusal_reason == REASON
        assert subject_request.closed_at == NOW + timedelta(days=2)
        subject_request.refresh_from_db()


@pytest.mark.parametrize("reason", ["", " \n"])
def test_refusal_requires_a_reason(person: User, reason: str) -> None:
    subject_request = subject_requests.open(person, "access")

    with pytest.raises(ValueError, match=r"A reason is required .*art\. 18, § 4"):
        subject_request.refuse(reason)

    subject_request.refresh_from_db()
    assert subject_request.status == "open"
    assert len(events(subject_request)) == 1


def test_closed_request_cannot_be_refused(person: User) -> None:
    subject_request = subject_requests.open(person, "access")
    # Read before the refusal, as in another process.
    stale = SubjectRequest.objects.get(pk=subject_request.pk)
    subject_request.refuse(REASON)

    for instance in (subject_request, stale):
        with pytest.raises(RequestClosedError, match=rf"{subject_request.pk} is not open"):
            instance.refuse("Another reason")

    subject_request.refresh_from_db()
    assert subject_request.refusal_reason == REASON
    assert len(events(subject_request)) == 2


# Audit


@pytest.mark.usefixtures("clock")
def test_opening_and_refusal_are_audited(person: User) -> None:
    operator = User.objects.create(username="dpo")

    subject_request = subject_requests.open(
        person, "access", requested_by=LAWYER, request=http_request(person)
    )
    subject_request.refuse(REASON, request=http_request(operator))

    # Neither the name of the representative nor the reason is in the trail.
    assert [
        (event.action, event.actor, event.subject, event.details)
        for event in events(subject_request)
    ] == [
        (
            "request.opened",
            str(person.pk),
            str(person.pk),
            {
                "kind": "access",
                "due_at": "2027-01-05T15:30:00+00:00",
                "deadline_source": "art. 19, II",
            },
        ),
        ("request.refused", str(operator.pk), str(person.pk), {"kind": "access"}),
    ]


def test_nothing_is_saved_if_the_event_fails(person: User, monkeypatch: pytest.MonkeyPatch) -> None:
    subject_request = subject_requests.open(person, "access")

    def fail(*args: Any, **kwargs: Any) -> None:
        raise DatabaseError("The audit event could not be written.")

    monkeypatch.setattr(audit, "record", fail)

    with pytest.raises(DatabaseError):
        subject_requests.open(person, "access")
    with pytest.raises(DatabaseError):
        subject_request.refuse(REASON)

    assert subject_request.status == "open"
    assert SubjectRequest.objects.get().status == "open"
