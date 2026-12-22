import hashlib
from collections.abc import Callable
from typing import Any

import pytest
from asgiref.sync import async_to_sync, iscoroutinefunction
from django.contrib.auth.models import AnonymousUser, User
from django.core.exceptions import PermissionDenied
from django.db import DatabaseError, IntegrityError, transaction
from django.http import HttpRequest, HttpResponse
from django.test import Client, RequestFactory
from django.views import View

from django_lgpd import LegalBasis, SensitiveBasis, audit, consent, purposes, signals
from django_lgpd.exceptions import AppendOnlyError
from django_lgpd.models import AuditEvent, ConsentRecord

TEXT = "I want to receive the school news and event invitations by email."


@pytest.fixture
def person(db: None) -> User:
    return User.objects.create(username="ana", email="ana@example.com")


def browser(**meta: Any) -> HttpRequest:
    headers = {"REMOTE_ADDR": "203.0.113.7", "HTTP_USER_AGENT": "Firefox/140.0", **meta}
    request = RequestFactory().post("/consent/", **headers)
    request.user = AnonymousUser()
    return request


def grant(person: User, **kwargs: Any) -> ConsentRecord:
    return consent.grant(person, "school-news", text_version="2026-12", **kwargs)


def records(person: User) -> list[tuple[str, str]]:
    return list(
        ConsentRecord.objects.filter(subject=str(person.pk)).values_list("action", "text_version")
    )


# Grant


def test_grant(person: User) -> None:
    record = grant(person, request=browser())

    record.refresh_from_db()
    assert (
        record.action,
        record.purpose,
        record.subject,
        record.text_version,
        record.text_digest,
        record.ip_address,
        record.user_agent,
    ) == (
        "granted",
        "school-news",
        str(person.pk),
        "2026-12",
        hashlib.sha256(TEXT.encode()).hexdigest(),
        "203.0.113.7",
        "Firefox/140.0",
    )
    assert record.created_at is not None
    assert str(record) == f"granted school-news {person.pk}"
    assert consent.has(person, "school-news") is True


def test_each_version_has_its_own_digest(person: User) -> None:
    old = consent.grant(person, "school-news", text_version="2026-11")
    assert (
        old.text_digest
        == hashlib.sha256(b"I want to receive the school news by email.").hexdigest()
    )
    assert old.text_digest != grant(person).text_digest


def test_grant_without_request_stores_no_ip_address_or_user_agent(person: User) -> None:
    record = grant(person)
    assert (record.ip_address, record.user_agent) == (None, "")


@pytest.mark.parametrize(
    ("remote_addr", "stored"),
    [("2001:db8::1", "2001:db8::1"), ("", None), ("not an address", None)],
)
def test_ip_address_comes_from_remote_addr(
    person: User, remote_addr: str, stored: str | None
) -> None:
    request = browser(REMOTE_ADDR=remote_addr, HTTP_X_FORWARDED_FOR="198.51.100.1")
    assert grant(person, request=request).ip_address == stored


def test_unregistered_text_version(person: User) -> None:
    events = AuditEvent.objects.count()
    with pytest.raises(
        LookupError, match=r"Purpose 'school-news': the text version '2027-01' is not registered\."
    ):
        consent.grant(person, "school-news", text_version="2027-01")
    assert records(person) == []
    assert AuditEvent.objects.count() == events


def test_unregistered_purpose(person: User) -> None:
    with pytest.raises(LookupError, match=r"The purpose 'unknown' is not registered\."):
        consent.grant(person, "unknown", text_version="2026-12")
    with pytest.raises(LookupError, match=r"The purpose 'unknown' is not registered\."):
        consent.has(person, "unknown")
    assert records(person) == []


def test_purpose_not_based_on_consent(person: User) -> None:
    with pytest.raises(
        ValueError, match=r"Purpose 'account' is not based on consent: its basis is 'contract'\."
    ):
        consent.grant(person, "account", text_version="2026-12")
    assert records(person) == []


@pytest.mark.usefixtures("registry")
def test_purpose_with_consent_for_sensitive_data(person: User) -> None:
    purposes.register(
        "health-contact",
        name="Health contact",
        basis=LegalBasis.VITAL_INTEREST,
        sensitive_basis=SensitiveBasis.CONSENT,
        fields=["school.Student.disability"],
        texts={"1": "I agree that the school keeps my health contact."},
    )
    consent.grant(person, "health-contact", text_version="1")
    assert consent.has(person, "health-contact") is True


@pytest.mark.parametrize(
    ("subject", "error", "message"),
    [
        (AnonymousUser(), TypeError, r"Expected an instance of auth\.User, not AnonymousUser\."),
        (User(username="new"), ValueError, r"The person has no primary key"),
    ],
)
@pytest.mark.django_db
def test_subject_must_be_a_saved_data_subject(
    subject: Any, error: type[Exception], message: str
) -> None:
    with pytest.raises(error, match=message):
        consent.grant(subject, "school-news", text_version="2026-12")
    with pytest.raises(error, match=message):
        consent.revoke(subject, "school-news")
    with pytest.raises(error, match=message):
        consent.has(subject, "school-news")


# Revoke and current state


def test_grant_revoke_and_grant_again(person: User) -> None:
    grant(person)
    revocation = consent.revoke(person, "school-news", request=browser())
    assert consent.has(person, "school-news") is False

    grant(person)

    assert consent.has(person, "school-news") is True
    assert records(person) == [("granted", "2026-12"), ("revoked", ""), ("granted", "2026-12")]
    assert (revocation.ip_address, revocation.user_agent, revocation.text_digest) == (
        "203.0.113.7",
        "Firefox/140.0",
        "",
    )


def test_no_consent_without_records(person: User) -> None:
    assert consent.has(person, "school-news") is False


def test_consent_belongs_to_one_person_and_one_purpose(person: User) -> None:
    other = User.objects.create(username="bia")
    grant(other)
    assert consent.has(person, "school-news") is False
    assert consent.has(other, "school-news") is True


def test_revocation_without_consent_is_recorded(person: User) -> None:
    consent.revoke(person, "school-news")
    assert records(person) == [("revoked", "")]
    assert consent.has(person, "school-news") is False


@pytest.mark.usefixtures("registry")
def test_revoke_a_purpose_that_left_the_code(person: User) -> None:
    grant(person)
    del purposes._registry["school-news"]  # Its row stays in the Purpose table.

    consent.revoke(person, "school-news")

    assert records(person) == [("granted", "2026-12"), ("revoked", "")]
    with pytest.raises(LookupError):
        grant(person)


def test_revoke_an_unknown_purpose(person: User) -> None:
    with pytest.raises(LookupError, match=r"The purpose 'unknown' is not registered\."):
        consent.revoke(person, "unknown")
    assert records(person) == []


# Append only

CHANGES: dict[str, Callable[[ConsentRecord], object]] = {
    "save": lambda record: record.save(),
    "delete": lambda record: record.delete(),
    "queryset update": lambda record: ConsentRecord.objects.filter(pk=record.pk).update(
        action="revoked"
    ),
    "queryset delete": lambda record: ConsentRecord.objects.filter(pk=record.pk).delete(),
    "bulk_update": lambda record: ConsentRecord.objects.bulk_update([record], ["action"]),
}


@pytest.mark.parametrize("change", CHANGES.values(), ids=CHANGES.keys())
def test_existing_record_cannot_change(
    person: User, change: Callable[[ConsentRecord], object]
) -> None:
    record = grant(person)
    record.action = "revoked"

    with pytest.raises(AppendOnlyError, match=r"Consent records cannot be (changed|deleted)"):
        change(record)

    assert ConsentRecord.objects.get(pk=record.pk).action == "granted"


def test_new_instance_with_the_key_of_a_record_does_not_replace_it(person: User) -> None:
    record = grant(person)
    copy = ConsentRecord(pk=record.pk, action="revoked", purpose="school-news", subject="x")

    with pytest.raises(IntegrityError), transaction.atomic():
        copy.save()

    assert ConsentRecord.objects.get(pk=record.pk).action == "granted"


# Signals


@pytest.fixture
def received() -> Any:
    calls: list[tuple[str, dict[str, Any]]] = []

    def receiver(signal: Any, **kwargs: Any) -> None:
        name = "granted" if signal is signals.consent_granted else "revoked"
        calls.append((name, kwargs))

    signals.consent_granted.connect(receiver)
    signals.consent_revoked.connect(receiver)
    yield calls
    signals.consent_granted.disconnect(receiver)
    signals.consent_revoked.disconnect(receiver)


def test_signals_are_sent_after_commit(
    person: User, received: list[Any], django_capture_on_commit_callbacks: Any
) -> None:
    with django_capture_on_commit_callbacks(execute=True):
        record = grant(person)
        revocation = consent.revoke(person, "school-news")
        assert received == []  # Not committed yet.

    assert received == [
        ("granted", {"sender": ConsentRecord, "record": record, "subject": person}),
        ("revoked", {"sender": ConsentRecord, "record": revocation, "subject": person}),
    ]


def test_no_signal_when_the_transaction_is_rolled_back(
    person: User, received: list[Any], django_capture_on_commit_callbacks: Any
) -> None:
    def grant_then_fail() -> None:
        with transaction.atomic():
            grant(person)
            raise RuntimeError("The view failed after the grant.")

    with (
        django_capture_on_commit_callbacks(execute=True) as callbacks,
        pytest.raises(RuntimeError),
    ):
        grant_then_fail()

    assert callbacks == []
    assert received == []
    assert records(person) == []


# Audit trail


def events(person: User) -> list[dict[str, Any]]:
    return [
        dict(row)
        for row in AuditEvent.objects.filter(subject=str(person.pk)).values(
            "action", "actor", "model", "object_id", "fields", "details"
        )
    ]


def test_grant_and_revocation_are_audited(person: User) -> None:
    operator = User.objects.create(username="operator")
    request = browser()
    request.user = operator

    record = grant(person, request=request)
    revocation = consent.revoke(person, "school-news", request=browser())

    assert events(person) == [
        {
            "action": "consent.granted",
            "actor": str(operator.pk),
            "model": "lgpd_django.ConsentRecord",
            "object_id": str(record.pk),
            "fields": [],
            "details": {"purpose": "school-news", "text_version": "2026-12"},
        },
        {
            "action": "consent.revoked",
            "actor": "",  # Anonymous user.
            "model": "lgpd_django.ConsentRecord",
            "object_id": str(revocation.pk),
            "fields": [],
            "details": {"purpose": "school-news", "text_version": ""},
        },
    ]
    # IP address and user agent stay in the record, not in the trail.
    assert "203.0.113.7" not in str(events(person))
    assert "Firefox" not in str(events(person))


def test_record_and_event_are_rolled_back_together(person: User) -> None:
    def grant_then_fail() -> None:
        with transaction.atomic():
            grant(person)
            raise RuntimeError("The view failed after the grant.")

    with pytest.raises(RuntimeError):
        grant_then_fail()

    assert records(person) == []
    assert events(person) == []


def test_no_record_if_the_event_fails(person: User, monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(*args: Any, **kwargs: Any) -> None:
        raise DatabaseError("The audit event could not be written.")

    monkeypatch.setattr(audit, "record", fail)

    with pytest.raises(DatabaseError):
        grant(person)

    assert records(person) == []


# Required in a view


def news(request: HttpRequest, page: int = 1) -> HttpResponse:
    """Show the news."""
    return HttpResponse(f"Page {page}")


async def async_news(request: HttpRequest, page: int = 1) -> HttpResponse:
    """Show the news."""
    return HttpResponse(f"Page {page}")


@pytest.fixture(params=[news, async_news], ids=["sync", "async"])
def call(request: pytest.FixtureRequest) -> Callable[..., HttpResponse]:
    """Decorate a view, call it as a user, and return the response."""
    view = request.param

    def call(user: Any, *args: Any, purpose: str = "school-news", **options: Any) -> Any:
        decorated = consent.required(purpose, **options)(view)
        assert iscoroutinefunction(decorated) is iscoroutinefunction(view)
        assert (decorated.__name__, decorated.__doc__) == (view.__name__, "Show the news.")
        http_request = RequestFactory().get("/news/?page=2&order=date")
        http_request.user = user
        run = async_to_sync(decorated) if iscoroutinefunction(view) else decorated
        return run(http_request, *args)

    return call


def test_view_runs_with_consent(person: User, call: Callable[..., HttpResponse]) -> None:
    grant(person)
    assert call(person, 3).content == b"Page 3"


def test_view_refused_without_consent(person: User, call: Callable[..., HttpResponse]) -> None:
    with pytest.raises(PermissionDenied, match=r"Consent to 'school-news' is required\."):
        call(person)


def test_view_refused_after_revocation(person: User, call: Callable[..., HttpResponse]) -> None:
    grant(person)
    consent.revoke(person, "school-news")
    with pytest.raises(PermissionDenied):
        call(person)


def test_view_refused_to_an_anonymous_user(call: Callable[..., HttpResponse]) -> None:
    with pytest.raises(PermissionDenied):
        call(AnonymousUser())


def test_refusal_is_a_403() -> None:
    assert Client().get("/news/").status_code == 403


@pytest.mark.parametrize(
    ("redirect_url", "location"),
    [
        ("/consent/", "/consent/?next=/news/%3Fpage%3D2%26order%3Ddate"),
        ("news-consent", "/consent/news/?next=/news/%3Fpage%3D2%26order%3Ddate"),
        ("/consent/?a=1", "/consent/?a=1&next=/news/%3Fpage%3D2%26order%3Ddate"),
        (
            "https://id.example.com/consent",
            "https://id.example.com/consent"
            "?next=http%3A//testserver/news/%3Fpage%3D2%26order%3Ddate",
        ),
    ],
)
def test_redirect_without_consent(
    person: User, call: Callable[..., HttpResponse], redirect_url: str, location: str
) -> None:
    response = call(person, redirect_url=redirect_url)
    assert (response.status_code, response["Location"]) == (302, location)

    grant(person)
    assert call(person, redirect_url=redirect_url).status_code == 200


def test_view_with_another_subject(person: User, call: Callable[..., HttpResponse]) -> None:
    grant(person)
    other = User.objects.create(username="bia")
    # A query, which an async view cannot run outside of a thread.
    response = call(other, get_subject=lambda request: User.objects.get(username="ana"))
    assert response.status_code == 200
    with pytest.raises(PermissionDenied):
        call(person, get_subject=lambda request: None)


@pytest.mark.parametrize(("purpose", "error"), [("unknown", LookupError), ("account", ValueError)])
def test_view_that_requires_an_invalid_purpose(
    person: User, call: Callable[..., HttpResponse], purpose: str, error: type[Exception]
) -> None:
    with pytest.raises(error, match=purpose):
        call(person, purpose=purpose)


class NewsView(View):
    def get(self, request: HttpRequest) -> HttpResponse:
        return HttpResponse("The news")


class AsyncNewsView(View):
    async def get(self, request: HttpRequest) -> HttpResponse:
        return HttpResponse("The news")


@pytest.mark.parametrize("view_class", [NewsView, AsyncNewsView])
def test_class_based_view(person: User, view_class: type[View]) -> None:
    view: Any = consent.required("school-news")(view_class.as_view())
    if iscoroutinefunction(view):
        view = async_to_sync(view)
    request = RequestFactory().get("/news/")
    request.user = person
    with pytest.raises(PermissionDenied):
        view(request)

    grant(person)
    assert view(request).content == b"The news"
