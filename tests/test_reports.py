from datetime import timedelta
from typing import Any

import pytest
from conftest import LoadOnly
from django.apps import apps
from django.contrib.auth.models import AnonymousUser, User
from django.core.checks import run_checks
from django.core.exceptions import ImproperlyConfigured
from django.db import DatabaseError, connection, models, transaction
from django.test import RequestFactory
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from school import anonymizers
from school.models import Enrollment, Grade, Scholar, Student

from django_lgpd import (
    LegalBasis,
    SensitiveBasis,
    audit,
    consent,
    personal_data,
    purposes,
    subject_requests,
)
from django_lgpd.checks import check_personal_data, check_purposes
from django_lgpd.exceptions import RequestClosedError
from django_lgpd.models import AuditEvent, SubjectRequest
from django_lgpd.reports import AccessReport, ModelData

CPF = "111.222.333-00"


def create_person(username: str, cpf: str = CPF, grades: int = 1) -> User:
    user = User.objects.create(username=username, email=f"{username}@example.com")
    student = Student.objects.create(user=user, cpf=cpf, disability="low vision")
    enrollment = Enrollment.objects.create(student=student)
    Grade.objects.bulk_create(
        Grade(enrollment=enrollment, comment=f"{username} {number}") for number in range(grades)
    )
    return user


@pytest.fixture
def person(db: None) -> User:
    create_person("bia", cpf="999.888.777-00")
    return create_person("ana")


def fulfil(person: User) -> AccessReport:
    return subject_requests.open(person, "access").fulfil()


def by_model(report: AccessReport) -> dict[str, ModelData]:
    return {data.model: data for data in report.data}


def messages(id: str) -> list[str]:
    return [str(message) for message in run_checks(tags=["lgpd"]) if message.id == id]


# Summary


def test_summary_names_the_kinds_of_data_without_the_values(person: User) -> None:
    events = AuditEvent.objects.count()

    kinds = subject_requests.summary(person)

    assert {kind.model: (kind.name, dict(kind.fields), kind.sensitive) for kind in kinds} == {
        "auth.User": (
            "user",
            {
                "username": "username",
                "first_name": "first name",
                "last_name": "last name",
                "email": "email address",
                "password": "password",
                "last_login": "last login",
            },
            (),
        ),
        "school.Student": (
            "student",
            {"cpf": "cpf", "disability": "disability"},
            ("disability",),
        ),
        "school.Grade": ("grade", {"comment": "comment"}, ()),
    }
    for value in (CPF, "low vision", "ana"):
        assert value not in repr(kinds)
    assert not SubjectRequest.objects.exists()
    assert AuditEvent.objects.count() == events


def test_summary_of_a_person_without_data(person: User) -> None:
    gone = User(pk=person.pk + 1000)
    assert subject_requests.summary(gone) == ()


def test_summary_needs_a_data_subject() -> None:
    with pytest.raises(TypeError, match=r"Expected an instance of auth\.User"):
        subject_requests.summary(AnonymousUser())  # type: ignore[arg-type]


# Report


def test_report_has_the_data_and_its_origin(person: User) -> None:
    report = fulfil(person)

    assert report.has_records is True
    assert report.subject == str(person.pk)
    data = by_model(report)
    assert data.keys() == {"auth.User", "school.Student", "school.Grade"}
    assert data["auth.User"].rows[0]["email"] == "ana@example.com"
    assert data["school.Student"].rows == ({"cpf": CPF, "disability": "low vision"},)
    assert data["school.Student"].origin == "Informed by the family at enrollment."
    assert data["school.Student"].sensitive == ("disability",)
    assert data["school.Grade"].rows == ({"comment": "ana 0"},)
    assert data["school.Grade"].origin == "Written by the teacher."
    # Nothing of another person.
    assert "bia" not in repr(report)
    assert "999.888.777-00" not in repr(report)


def test_report_has_the_purposes_bases_and_criteria(person: User) -> None:
    report = fulfil(person)

    found = {purpose.key: purpose for purpose in report.purposes}
    assert found.keys() == {"account", "enrollment", "special-education", "school-news"}
    support = found["special-education"]
    assert (support.name, support.basis, support.sensitive_basis, support.criteria) == (
        "Special education support",
        LegalBasis.LEGAL_OBLIGATION,
        SensitiveBasis.LEGAL_OBLIGATION,
        "Read only by the support teachers.",
    )
    # The person is not a Scholar, so this purpose shows only the data that exists.
    assert found["enrollment"].fields == ("school.Grade.comment", "school.Student.cpf")
    assert report.missing == ()


def test_report_leaves_out_purposes_that_use_none_of_the_data(db: None) -> None:
    user = User.objects.create(username="caio")
    assert [purpose.key for purpose in fulfil(user).purposes] == ["account", "school-news"]


def test_rows_hidden_by_a_manager_are_in_the_report(person: User) -> None:
    Grade.objects.filter(comment="ana 0").update(deleted=True)
    assert by_model(fulfil(person))["school.Grade"].rows == ({"comment": "ana 0"},)


@pytest.mark.usefixtures("registry")
def test_inherited_field_is_reported_once_with_its_purpose(db: None) -> None:
    user = User.objects.create(username="davi")
    Scholar.objects.create(user=user, cpf=CPF, reason="merit")
    purposes.register(
        "grant",
        name="Grant",
        basis=LegalBasis.CONTRACT,
        criteria="Merit",
        # The column is in the table of Student.
        fields=["school.Scholar.cpf"],
    )

    report = fulfil(user)

    data = by_model(report)
    assert data["school.Scholar"].rows == ({"reason": "merit"},)
    assert data["school.Scholar"].origin == "Informed by the family at enrollment."
    assert data["school.Student"].rows == ({"cpf": CPF, "disability": ""},)
    assert report.purposes[-1].key == "grant"
    assert report.purposes[-1].fields == ("school.Student.cpf",)


def test_report_has_the_consents_and_the_requests(person: User) -> None:
    request = RequestFactory().post("/", REMOTE_ADDR="203.0.113.7", HTTP_USER_AGENT="Firefox")
    consent.grant(person, "school-news", text_version="2026-12", request=request)
    other = User.objects.get(username="bia")
    consent.revoke(other, "school-news")
    subject_requests.open(other, "access")
    refused = subject_requests.open(
        person, "erasure", received_at=timezone.now() - timedelta(days=1)
    )
    refused.refuse("The enrollment is active.")

    report = fulfil(person)

    assert [
        (row["action"], row["purpose"], row["text_version"], row["ip_address"], row["user_agent"])
        for row in report.consents
    ] == [("granted", "school-news", "2026-12", "203.0.113.7", "Firefox")]
    assert [(row["kind"], row["status"], row["refusal_reason"]) for row in report.requests] == [
        ("erasure", "refused", "The enrollment is active."),
        ("access", "fulfilled", ""),
    ]


def test_person_without_data(person: User) -> None:
    subject_request = subject_requests.open(person, "access")
    person.delete()

    report = subject_request.fulfil()

    assert report.has_records is False
    assert (report.data, report.purposes, report.consents, report.missing) == ((), (), (), ())
    assert subject_request.status == "fulfilled"


def test_consents_that_outlive_the_person_are_records(person: User) -> None:
    consent.grant(person, "school-news", text_version="2026-12")
    subject_request = subject_requests.open(person, "access")
    person.delete()

    report = subject_request.fulfil()

    assert report.data == ()
    assert report.has_records is True


def test_number_of_queries_does_not_depend_on_the_rows(db: None) -> None:
    counts = set()
    for number in (10, 1000):
        user = create_person(f"person{number}", grades=number)
        subject_request = subject_requests.open(user, "access")
        with CaptureQueriesContext(
            connection,
        ) as queries:
            report = subject_request.fulfil()
        assert len(by_model(report)["school.Grade"].rows) == number
        counts.add(len(queries))
    assert len(counts) == 1


@pytest.mark.usefixtures("registry")
def test_report_says_what_the_project_did_not_declare(person: User) -> None:
    personal_data._registered.pop(User)
    personal_data.register(
        User, subject="self", fields={"email": anonymizers.EMAIL, "username": anonymizers.NAME}
    )
    purposes._registry.clear()
    purposes.register(
        "contact", name="Contact", basis=LegalBasis.CONTRACT, fields=["auth.User.email"]
    )

    assert set(fulfil(person).missing) == {
        "auth.User has no origin.",
        "Purpose 'contact' has no criteria.",
        "auth.User.username has no purpose.",
        "school.Student.cpf has no purpose.",
        "school.Student.disability has no purpose.",
        "school.Grade.comment has no purpose.",
    }


# Closing the request


def test_fulfil_closes_the_request_and_is_audited(person: User) -> None:
    subject_request = subject_requests.open(person, "access")
    operator = User.objects.create(username="dpo")
    request = RequestFactory().post("/")
    request.user = operator

    subject_request.fulfil(request=request)

    assert subject_request.status == "fulfilled"
    subject_request.refresh_from_db()
    assert subject_request.status == "fulfilled"
    assert subject_request.closed_at is not None
    event = AuditEvent.objects.get(action="request.fulfilled")
    assert (event.actor, event.subject) == (str(operator.pk), str(person.pk))
    assert (event.model, event.object_id) == (
        "lgpd_django.SubjectRequest",
        str(subject_request.pk),
    )
    assert "school.Student.cpf" in event.fields
    assert "school.Scholar.reason" not in event.fields
    assert event.details == {
        "kind": "access",
        "rows": {"auth.User": 1, "school.Student": 1, "school.Grade": 1},
    }
    for value in (CPF, "low vision", "ana@example.com"):
        assert value not in repr((event.fields, event.details))


def test_closed_request_cannot_be_fulfilled(person: User) -> None:
    subject_request = subject_requests.open(person, "access")
    stale = SubjectRequest.objects.get(pk=subject_request.pk)
    subject_request.fulfil()

    with pytest.raises(RequestClosedError):
        stale.fulfil()
    with pytest.raises(RequestClosedError):
        stale.refuse("Too late")
    assert AuditEvent.objects.filter(action="request.fulfilled").count() == 1


def test_erasure_cannot_be_fulfilled_yet(person: User) -> None:
    subject_request = subject_requests.open(person, "erasure")
    with pytest.raises(NotImplementedError, match="'erasure' is not supported yet"):
        subject_request.fulfil()
    subject_request.refresh_from_db()
    assert subject_request.status == "open"


def test_request_stays_open_if_the_event_fails(
    person: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    subject_request = subject_requests.open(person, "access")

    def fail(*args: Any, **kwargs: Any) -> None:
        raise DatabaseError("The audit event could not be written.")

    monkeypatch.setattr(audit, "record", fail)

    with pytest.raises(DatabaseError):
        subject_request.fulfil()

    assert subject_request.status == "open"
    assert SubjectRequest.objects.get().status == "open"


def test_request_stays_open_if_the_delivery_fails(person: User) -> None:
    subject_request = subject_requests.open(person, "access")

    def deliver() -> None:
        with transaction.atomic():
            subject_request.fulfil()
            raise OSError("The mail server is down.")

    with pytest.raises(OSError, match="mail"):
        deliver()

    assert SubjectRequest.objects.get().status == "open"
    assert not AuditEvent.objects.filter(action="request.fulfilled").exists()
    # The same instance can try again.
    subject_request.fulfil()
    assert SubjectRequest.objects.get().status == "fulfilled"


# Declaring the origin and the criteria


def test_model_overrides_the_origin_of_its_base(load_only: LoadOnly) -> None:
    class Base(models.Model):
        name = models.TextField()

        class Meta:
            abstract = True
            app_label = "school"

        class PersonalData:
            subject = "user"
            origin = "From the base"
            fields = {"name": anonymizers.NAME}

    class Inherits(Base):
        user = models.ForeignKey(User, on_delete=models.CASCADE)

    class Overrides(Base):
        user = models.ForeignKey(User, on_delete=models.CASCADE)

        class PersonalData:
            origin = " From the model "

    load_only(Inherits, Overrides)

    assert personal_data.get(Inherits).origin == "From the base"
    assert personal_data.get(Overrides).origin == "From the model"


@pytest.mark.usefixtures("registry")
def test_origin_and_criteria_must_be_texts() -> None:
    with pytest.raises(ImproperlyConfigured, match=r"school\.Enrollment: origin must be a text"):
        personal_data.register(
            Enrollment,
            subject="student__user",
            fields={},
            origin=["school"],  # type: ignore[arg-type]
        )
    with pytest.raises(ImproperlyConfigured, match="'x': criteria must be a text, not 1"):
        purposes.register(
            "x",
            name="X",
            basis=LegalBasis.CONTRACT,
            fields=["auth.User.email"],
            criteria=1,  # type: ignore[arg-type]
        )


@pytest.mark.usefixtures("registry")
def test_w004_model_without_origin() -> None:
    # A declaration without personal fields, such as Enrollment, needs no origin.
    personal_data.register(Enrollment, subject="student__user", fields={})
    assert messages("lgpd.W004") == []

    personal_data._registered.pop(User)
    personal_data.register(User, subject="self", fields={"email": anonymizers.EMAIL}, origin=" ")

    (message,) = messages("lgpd.W004")
    assert message.startswith("auth.User: (lgpd.W004) The declaration does not say where")
    school = [apps.get_app_config("school")]
    assert "lgpd.W004" not in {found.id for found in check_personal_data(school)}


@pytest.mark.usefixtures("registry")
def test_w005_purpose_without_criteria() -> None:
    assert messages("lgpd.W005") == []

    purposes.register("x", name="X", basis=LegalBasis.CONTRACT, fields=["auth.User.email"])

    (message,) = messages("lgpd.W005")
    assert message.startswith("Purpose 'x': (lgpd.W005) The purpose has no criteria.")
    for label, found in (("auth", True), ("school", False)):
        ids = {error.id for error in check_purposes([apps.get_app_config(label)])}
        assert ("lgpd.W005" in ids) is found
