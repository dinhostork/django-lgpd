import io
from typing import Any

import pytest
from conftest import LoadOnly
from django.apps import apps
from django.apps.registry import Apps
from django.contrib.auth.models import User
from django.core.checks import CheckMessage, run_checks
from django.core.exceptions import ImproperlyConfigured
from django.core.management import call_command
from django.db import DatabaseError, connection, models
from django.db.migrations.loader import MigrationLoader
from django.db.models import Max
from django.test.utils import CaptureQueriesContext
from pytest_django import Settings
from school import anonymizers

from django_lgpd import LegalBasis, SensitiveBasis, audit, purposes
from django_lgpd.checks import check_purposes
from django_lgpd.models import AuditEvent, Purpose


def register(key: str = "newsletter", **kwargs: Any) -> None:
    arguments = {
        "name": "Newsletter",
        "basis": LegalBasis.CONSENT,
        "fields": ["auth.User.email"],
        **kwargs,
    }
    purposes.register(key, **arguments)


def rows() -> dict[str, tuple[str, str, list[str], bool]]:
    return {row.key: (row.name, row.basis, row.fields, row.active) for row in Purpose.objects.all()}


def messages(id: str) -> list[str]:
    return [str(message) for message in run_checks(tags=["lgpd"]) if message.id == id]


# Legal bases


def test_legal_bases_are_the_ten_items_of_art_7() -> None:
    # The values are stored in the database. Changing one needs a data migration.
    assert LegalBasis.values == [
        "consent",
        "legal_obligation",
        "public_policy",
        "research",
        "contract",
        "legal_claims",
        "vital_interest",
        "health_protection",
        "legitimate_interest",
        "credit_protection",
    ]
    assert str(LegalBasis.CONSENT.label) == "Consent (art. 7, I)"
    assert str(LegalBasis.CREDIT_PROTECTION.label) == "Credit protection (art. 7, X)"


def test_sensitive_bases_are_the_items_of_art_11() -> None:
    # The values are stored in the database. Changing one needs a data migration.
    assert SensitiveBasis.values == [
        "consent",
        "legal_obligation",
        "public_policy",
        "research",
        "exercise_of_rights",
        "vital_interest",
        "health_protection",
        "fraud_prevention",
    ]
    assert str(SensitiveBasis.CONSENT.label) == "Specific and highlighted consent (art. 11, I)"
    assert str(SensitiveBasis.EXERCISE_OF_RIGHTS.label) == (
        "Exercise of rights, in a contract or in proceedings (art. 11, II, d)"
    )


# Discovery


def test_purposes_in_lgpd_py_are_discovered() -> None:
    assert [definition.key for definition in purposes.registered()] == [
        "account",
        "enrollment",
        "special-education",
        "school-news",
    ]
    definition = purposes.get("enrollment")
    assert definition.basis is LegalBasis.LEGAL_OBLIGATION
    assert definition.name == "School enrollment and grades"
    assert str(definition) == "Purpose 'enrollment'"


def test_unknown_purpose() -> None:
    with pytest.raises(LookupError, match=r"The purpose 'nothing' is not registered\."):
        purposes.get("nothing")


# Registration


@pytest.mark.usefixtures("registry")
def test_register() -> None:
    register(fields=["auth.User.last_name", "auth.User.email", "auth.User.email"])

    definition = purposes.get("newsletter")
    assert definition.basis is LegalBasis.CONSENT
    assert definition.fields == ("auth.User.email", "auth.User.last_name")
    assert definition.sensitive_basis is None


@pytest.mark.usefixtures("registry")
def test_register_with_a_sensitive_basis() -> None:
    register(sensitive_basis=SensitiveBasis.CONSENT)
    assert purposes.get("newsletter").sensitive_basis is SensitiveBasis.CONSENT


@pytest.mark.usefixtures("registry")
@pytest.mark.parametrize("sensitive_basis", [LegalBasis.CONSENT, "consent", "", 1])
def test_sensitive_basis_must_be_a_member_of_sensitive_basis(sensitive_basis: object) -> None:
    with pytest.raises(
        ImproperlyConfigured,
        match=r"Purpose 'newsletter': sensitive_basis must be a SensitiveBasis, such as "
        r"SensitiveBasis\.CONSENT, or None",
    ):
        register(sensitive_basis=sensitive_basis)
    with pytest.raises(LookupError):
        purposes.get("newsletter")


@pytest.mark.usefixtures("registry")
def test_purpose_without_a_legal_basis() -> None:
    with pytest.raises(TypeError, match="basis"):
        purposes.register("newsletter", name="Newsletter", fields=["auth.User.email"])  # type: ignore[call-arg]
    assert "newsletter" not in {definition.key for definition in purposes.registered()}


@pytest.mark.usefixtures("registry")
@pytest.mark.parametrize("basis", [None, "", "consent", 1])
def test_legal_basis_must_be_a_member_of_legal_basis(basis: object) -> None:
    with pytest.raises(
        ImproperlyConfigured,
        match=r"Purpose 'newsletter': basis must be a LegalBasis, such as LegalBasis\.CONSENT",
    ):
        register(basis=basis)
    with pytest.raises(LookupError):
        purposes.get("newsletter")


@pytest.mark.usefixtures("registry")
@pytest.mark.parametrize("key", ["", "with space", "dot.ted", "x" * 101, None])
def test_invalid_key(key: Any) -> None:
    with pytest.raises(ImproperlyConfigured, match="The key of a purpose must have 1 to 100"):
        register(key)


@pytest.mark.usefixtures("registry")
def test_key_registered_twice() -> None:
    with pytest.raises(
        ImproperlyConfigured, match=r"The purpose 'account' is already registered\."
    ):
        register("account")


@pytest.mark.usefixtures("registry")
@pytest.mark.parametrize("name", ["", "   ", "x" * 201, None])
def test_invalid_name(name: Any) -> None:
    with pytest.raises(ImproperlyConfigured, match="name must be a text of 1 to 200 characters"):
        register(name=name)


@pytest.mark.usefixtures("registry")
@pytest.mark.parametrize(
    ("fields", "message"),
    [
        ("auth.User.email", "fields must be a list of field names"),
        ({"auth.User.email": 1}, "fields must be a list of field names"),
        (None, "fields must be a list of field names"),
        ([], "fields must name at least one field"),
        (["email"], "'email' must have the form 'app_label.Model.field'"),
        (["auth.User"], "'auth.User' must have the form"),
        (["auth.User.email.domain"], "'auth.User.email.domain' must have the form"),
        (["auth.User. email"], "must have the form"),
        ([1], "1 must have the form"),
    ],
)
def test_invalid_fields(fields: Any, message: str) -> None:
    with pytest.raises(ImproperlyConfigured, match=message):
        register(fields=fields)


# Texts of consent


@pytest.mark.usefixtures("registry")
def test_register_texts_of_consent() -> None:
    register(texts={"2026-12": "Second text.", "2026-01.a_b": "First text."})

    definition = purposes.get("newsletter")
    assert definition.uses_consent is True
    assert definition.texts == (("2026-01.a_b", "First text."), ("2026-12", "Second text."))
    assert definition.text("2026-12") == "Second text."
    with pytest.raises(
        LookupError, match=r"Purpose 'newsletter': the text version '2027' is not registered\."
    ):
        definition.text("2027")


@pytest.mark.usefixtures("registry")
def test_texts_for_consent_given_for_sensitive_data() -> None:
    register(
        basis=LegalBasis.VITAL_INTEREST,
        sensitive_basis=SensitiveBasis.CONSENT,
        texts={"1": "I agree."},
    )
    assert purposes.get("newsletter").uses_consent is True


@pytest.mark.usefixtures("registry")
def test_purpose_without_texts() -> None:
    register()
    assert purposes.get("newsletter").texts == ()
    register("account-2", basis=LegalBasis.CONTRACT)
    assert purposes.get("account-2").uses_consent is False


@pytest.mark.usefixtures("registry")
def test_texts_only_for_a_purpose_based_on_consent() -> None:
    with pytest.raises(
        ImproperlyConfigured,
        match=r"Purpose 'newsletter': texts are only for a purpose based on consent",
    ):
        register(basis=LegalBasis.CONTRACT, texts={"1": "I agree."})
    with pytest.raises(LookupError):
        purposes.get("newsletter")


@pytest.mark.usefixtures("registry")
@pytest.mark.parametrize(
    ("texts", "message"),
    [
        (["I agree."], "texts must be a dictionary of version and text"),
        ("I agree.", "texts must be a dictionary of version and text"),
        ({"": "I agree."}, "the text version '' must have 1 to 50 letters"),
        ({"v 1": "I agree."}, "the text version 'v 1' must have"),
        ({"v" * 51: "I agree."}, "must have 1 to 50 letters"),
        ({1: "I agree."}, "the text version 1 must have"),
        ({"1": ""}, "the text of version '1' must not be empty"),
        ({"1": "  "}, "the text of version '1' must not be empty"),
        ({"1": None}, "the text of version '1' must not be empty"),
    ],
)
def test_invalid_texts(texts: Any, message: str) -> None:
    with pytest.raises(ImproperlyConfigured, match=message):
        register(texts=texts)


# Synchronisation with the Purpose table


@pytest.mark.django_db
def test_migrate_creates_the_purposes() -> None:
    # pytest-django ran migrate to create the test database.
    assert rows() == {
        "account": (
            "User account",
            "contract",
            [
                "auth.User.email",
                "auth.User.first_name",
                "auth.User.last_login",
                "auth.User.last_name",
                "auth.User.password",
                "auth.User.username",
            ],
            True,
        ),
        "enrollment": (
            "School enrollment and grades",
            "legal_obligation",
            ["school.Grade.comment", "school.Scholar.reason", "school.Student.cpf"],
            True,
        ),
        "special-education": (
            "Special education support",
            "legal_obligation",
            ["school.Student.disability"],
            True,
        ),
        "school-news": (
            "School news by email",
            "consent",
            ["auth.User.email", "auth.User.first_name"],
            True,
        ),
    }
    assert str(Purpose.objects.get(key="account")) == "User account"
    sensitive_bases = dict(Purpose.objects.values_list("key", "sensitive_basis"))
    assert sensitive_bases == {
        "account": "",
        "enrollment": "",
        "special-education": "legal_obligation",
        "school-news": "",
    }


@pytest.mark.django_db
@pytest.mark.usefixtures("registry")
def test_migrate_updates_the_table_and_deactivates_removed_purposes() -> None:
    removed = Purpose.objects.get(key="special-education")
    del purposes._registry["special-education"]
    del purposes._registry["enrollment"]
    register(
        "enrollment", name="Enrollment", basis=LegalBasis.CONTRACT, fields=["school.Student.cpf"]
    )
    register("newsletter")
    output = io.StringIO()

    call_command("migrate", verbosity=1, stdout=output)

    assert "Purposes: 1 created, 1 updated, 1 deactivated." in output.getvalue()
    assert rows()["enrollment"] == ("Enrollment", "contract", ["school.Student.cpf"], True)
    assert rows()["newsletter"] == ("Newsletter", "consent", ["auth.User.email"], True)
    # Kept, with what it was when it left the code.
    assert rows()["special-education"] == (
        "Special education support",
        "legal_obligation",
        ["school.Student.disability"],
        False,
    )
    assert Purpose.objects.get(key="special-education").updated_at > removed.updated_at
    assert Purpose.objects.count() == 5


@pytest.mark.django_db
@pytest.mark.usefixtures("registry")
def test_purpose_that_returns_to_the_code_is_reactivated() -> None:
    definition = purposes._registry.pop("special-education")
    purposes.sync(verbosity=0)
    assert rows()["special-education"][3] is False

    purposes._registry["special-education"] = definition
    purposes.sync(verbosity=0)

    assert rows()["special-education"][3] is True


@pytest.mark.django_db
def test_nothing_to_change() -> None:
    output = io.StringIO()
    with CaptureQueriesContext(connection) as queries:
        purposes.sync(stdout=output)
    assert [
        query["sql"]
        for query in queries
        if not query["sql"].startswith(("SELECT", "SAVEPOINT", "RELEASE"))
    ] == []
    assert output.getvalue() == ""


@pytest.mark.django_db
@pytest.mark.usefixtures("registry")
def test_report_goes_to_standard_output_by_default(capsys: pytest.CaptureFixture[str]) -> None:
    register()
    purposes.sync()
    assert capsys.readouterr().out == "Purposes: 1 created, 0 updated, 0 deactivated.\n"


@pytest.mark.django_db
@pytest.mark.usefixtures("registry")
def test_no_report_with_verbosity_0(capsys: pytest.CaptureFixture[str]) -> None:
    register()
    purposes.sync(verbosity=0)
    assert capsys.readouterr().out == ""
    assert "newsletter" in rows()


def test_nothing_happens_before_the_table_exists() -> None:
    # The migration of django_lgpd has not run, so the state of the migrations has no Purpose.
    # Without the django_db mark, any query would fail.
    purposes.sync(apps=Apps(installed_apps=()))


class NoPurposes:
    def allow_migrate(self, db: str, app_label: str, **hints: Any) -> bool | None:
        return False if app_label == "lgpd_django" else None


@pytest.mark.django_db
@pytest.mark.usefixtures("registry")
def test_database_where_the_router_refuses_the_table(settings: Settings) -> None:
    settings.DATABASE_ROUTERS = [NoPurposes()]
    register()
    purposes.sync(verbosity=0)
    assert "newsletter" not in rows()


# Audit events of the synchronisation


def synced_events() -> list[dict[str, Any]]:
    """Synchronise, and return the events it wrote."""
    last = AuditEvent.objects.aggregate(last=Max("pk"))["last"] or 0
    purposes.sync(verbosity=0)
    events = AuditEvent.objects.filter(pk__gt=last)
    return [
        dict(row)
        for row in events.values(
            "action", "actor", "subject", "model", "object_id", "fields", "details"
        )
    ]


SPECIAL_EDUCATION = {
    "name": "Special education support",
    "basis": "legal_obligation",
    "sensitive_basis": "legal_obligation",
    "fields": ["school.Student.disability"],
    "active": True,
}


def event(action: str, key: str, old: object, new: object) -> dict[str, Any]:
    return {
        "action": action,
        "actor": "",
        "subject": "",
        "model": "lgpd_django.Purpose",
        "object_id": key,
        "fields": [],
        "details": {"old": old, "new": new},
    }


@pytest.mark.django_db
def test_migrate_records_the_purposes_it_created() -> None:
    # pytest-django ran migrate to create the test database.
    created = AuditEvent.objects.filter(action="purpose.created", model="lgpd_django.Purpose")
    assert sorted(created.values_list("object_id", flat=True)) == [
        "account",
        "enrollment",
        "school-news",
        "special-education",
    ]
    assert created.get(object_id="special-education").details == {
        "old": None,
        "new": SPECIAL_EDUCATION,
    }


@pytest.mark.django_db
@pytest.mark.usefixtures("registry")
def test_new_purpose_is_recorded() -> None:
    register()
    assert synced_events() == [
        event(
            "purpose.created",
            "newsletter",
            None,
            {
                "name": "Newsletter",
                "basis": "consent",
                "sensitive_basis": "",
                "fields": ["auth.User.email"],
                "active": True,
            },
        )
    ]


@pytest.mark.django_db
@pytest.mark.usefixtures("registry")
def test_changed_purpose_is_recorded_with_old_and_new_values() -> None:
    del purposes._registry["special-education"]
    register(
        "special-education",
        name="Inclusion",
        basis=LegalBasis.HEALTH_PROTECTION,
        sensitive_basis=SensitiveBasis.HEALTH_PROTECTION,
        fields=["school.Student.disability", "school.Student.cpf"],
    )
    assert synced_events() == [
        event(
            "purpose.changed",
            "special-education",
            SPECIAL_EDUCATION,
            {
                "name": "Inclusion",
                "basis": "health_protection",
                "sensitive_basis": "health_protection",
                "fields": ["school.Student.cpf", "school.Student.disability"],
                "active": True,
            },
        )
    ]


@pytest.mark.django_db
@pytest.mark.usefixtures("registry")
def test_deactivated_and_reactivated_purpose_is_recorded() -> None:
    definition = purposes._registry.pop("special-education")
    inactive = {**SPECIAL_EDUCATION, "active": False}
    assert synced_events() == [
        event("purpose.deactivated", "special-education", SPECIAL_EDUCATION, inactive)
    ]
    assert synced_events() == []  # Already inactive.

    purposes._registry["special-education"] = definition
    assert synced_events() == [
        event("purpose.reactivated", "special-education", inactive, SPECIAL_EDUCATION)
    ]


@pytest.mark.django_db
def test_no_event_without_a_change() -> None:
    assert synced_events() == []


@pytest.mark.django_db
@pytest.mark.usefixtures("registry")
def test_migrate_writes_the_events() -> None:
    register()
    last = AuditEvent.objects.aggregate(last=Max("pk"))["last"]
    call_command("migrate", verbosity=0)
    assert list(AuditEvent.objects.filter(pk__gt=last).values_list("action", "object_id")) == [
        ("purpose.created", "newsletter")
    ]


@pytest.mark.django_db
@pytest.mark.usefixtures("registry")
def test_purpose_is_not_changed_if_its_event_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = []

    def fail_on_the_second(*args: Any, **kwargs: Any) -> None:
        calls.append(args)
        if len(calls) == 2:
            raise DatabaseError("The audit event could not be written.")
        audit.record(*args, **kwargs)

    monkeypatch.setattr(audit, "record", fail_on_the_second)
    register()
    register("alumni", name="Alumni", basis=LegalBasis.LEGITIMATE_INTEREST)
    del purposes._registry["special-education"]
    before = rows()

    with pytest.raises(DatabaseError):
        purposes.sync(verbosity=0)

    # The first purpose and its event were written before the failure, and are undone with it.
    assert rows() == before
    assert not AuditEvent.objects.filter(object_id__in=["newsletter", "alumni"]).exists()


class NoAuditEvents:
    def allow_migrate(self, db: str, app_label: str, **hints: Any) -> bool | None:
        return False if hints.get("model_name") == "auditevent" else None


@pytest.mark.django_db
@pytest.mark.usefixtures("registry")
def test_database_where_the_router_refuses_the_audit_events(settings: Settings) -> None:
    settings.DATABASE_ROUTERS = [NoAuditEvents()]
    register()
    purposes.sync(verbosity=0)
    assert "newsletter" not in rows()


@pytest.mark.django_db
@pytest.mark.usefixtures("registry")
def test_nothing_happens_before_the_audit_table_exists() -> None:
    state = MigrationLoader(connection).project_state(
        ("lgpd_django", "0002_purpose_sensitive_basis")
    )
    register()
    purposes.sync(apps=state.apps, verbosity=0)
    assert "newsletter" not in rows()


# lgpd.W003


@pytest.mark.usefixtures("registry")
def test_personal_field_that_no_purpose_uses() -> None:
    del purposes._registry["special-education"]

    assert messages("lgpd.W003") == [
        "school.Student: (lgpd.W003) The personal field 'disability' is not used by any purpose.\n"
        "\tHINT: Add it to the fields of a purpose with purposes.register() in lgpd.py. "
        "If no purpose needs it, consider not keeping it."
    ]


@pytest.mark.usefixtures("registry")
def test_inherited_field_counts_for_the_table_that_has_it() -> None:
    del purposes._registry["enrollment"]
    register(
        "enrollment",
        basis=LegalBasis.LEGAL_OBLIGATION,
        fields=["school.Scholar.cpf", "school.Scholar.reason", "school.Grade.comment"],
    )
    assert messages("lgpd.W003") == []


def test_name_that_is_not_a_column_is_left_to_e002(load_only: LoadOnly) -> None:
    class Order(models.Model):
        user = models.ForeignKey(User, on_delete=models.CASCADE)

        class Meta:
            app_label = "school"

        class PersonalData:
            subject = "user"
            fields = {"phone": anonymizers.TEXT}

    load_only(Order)

    assert not [message for message in messages("lgpd.W003") if "Order" in message]


# lgpd.E005


@pytest.mark.usefixtures("registry")
@pytest.mark.parametrize(
    ("field", "message"),
    [
        (
            "school.Missing.name",
            "The field 'school.Missing.name' is in 'school.Missing', which is not installed.",
        ),
        ("school.Student.nothing", "The field 'school.Student.nothing' does not exist."),
        (
            "school.Student.created_at",
            "The field 'school.Student.created_at' is in 'not_personal'. "
            "A purpose lists personal fields.",
        ),
        (
            "school.Student.user",
            "The field 'school.Student.user' is not in the 'fields' of school.Student.",
        ),
        (
            "school.Student.enrollment",
            "The field 'school.Student.enrollment' is not in the 'fields' of school.Student.",
        ),
        (
            "auth.Group.name",
            "The field 'auth.Group.name' cannot be used: "
            "auth.Group does not declare its personal data.",
        ),
    ],
)
def test_invalid_field_of_a_purpose(field: str, message: str) -> None:
    register(fields=["auth.User.email", field])

    assert messages("lgpd.E005") == [f"Purpose 'newsletter': (lgpd.E005) {message}"]


@pytest.mark.usefixtures("registry")
def test_e005_only_for_the_apps_checked() -> None:
    register(fields=["school.Student.nothing", "school.Missing.name"])

    def ids(*labels: str) -> list[str]:
        app_configs = [apps.get_app_config(label) for label in labels]
        return [message.msg for message in check_purposes(app_configs) if message.id == "lgpd.E005"]

    assert ids("auth") == []
    assert ids("school") == ["The field 'school.Student.nothing' does not exist."]
    found: list[CheckMessage] = check_purposes(None)
    assert len([message for message in found if message.id == "lgpd.E005"]) == 2


def test_project_purposes_cover_every_personal_field() -> None:
    assert check_purposes(None) == []


@pytest.mark.django_db
@pytest.mark.usefixtures("registry")
def test_migrate_updates_the_sensitive_basis() -> None:
    definition = purposes._registry.pop("special-education")
    purposes.register(
        "special-education",
        name=definition.name,
        basis=definition.basis,
        sensitive_basis=SensitiveBasis.HEALTH_PROTECTION,
        fields=definition.fields,
    )
    output = io.StringIO()

    purposes.sync(stdout=output)

    assert output.getvalue() == "Purposes: 0 created, 1 updated, 0 deactivated.\n"
    row = Purpose.objects.get(key="special-education")
    assert row.sensitive_basis == "health_protection"


# lgpd.E004


@pytest.mark.usefixtures("registry")
def test_sensitive_field_without_a_sensitive_basis() -> None:
    register("care", fields=["school.Student.disability", "school.Student.cpf"])

    assert messages("lgpd.E004") == [
        "Purpose 'care': (lgpd.E004) The purpose uses sensitive data in "
        "'school.Student.disability', but has no sensitive_basis.\n"
        "\tHINT: Add sensitive_basis with a basis from art. 11, such as SensitiveBasis.CONSENT. "
        "The bases of art. 7 do not cover sensitive data."
    ]


@pytest.mark.usefixtures("registry")
def test_sensitive_field_with_a_sensitive_basis() -> None:
    register(
        "care",
        fields=["school.Student.disability"],
        sensitive_basis=SensitiveBasis.HEALTH_PROTECTION,
    )
    assert messages("lgpd.E004") == []


@pytest.mark.usefixtures("registry")
def test_inherited_sensitive_field_without_a_sensitive_basis() -> None:
    register("care", fields=["school.Scholar.disability", "school.Scholar.reason"])

    assert [message.split(", but")[0] for message in messages("lgpd.E004")] == [
        "Purpose 'care': (lgpd.E004) The purpose uses sensitive data in 'school.Scholar.disability'"
    ]


@pytest.mark.usefixtures("registry")
def test_purpose_without_sensitive_fields_needs_no_sensitive_basis() -> None:
    register("care", fields=["school.Student.cpf", "school.Student.nothing"])
    assert messages("lgpd.E004") == []


@pytest.mark.usefixtures("registry")
def test_e004_only_for_the_apps_checked() -> None:
    register("care", fields=["auth.User.email", "school.Student.disability"])

    def e004(label: str) -> list[CheckMessage]:
        found = check_purposes([apps.get_app_config(label)])
        return [message for message in found if message.id == "lgpd.E004"]

    assert e004("auth") == []
    assert len(e004("school")) == 1
