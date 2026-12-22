from dataclasses import replace

import pytest
from conftest import LoadOnly
from django.apps import apps
from django.contrib.auth.models import Group, User
from django.core.checks import CheckMessage, run_checks
from django.db import models
from pytest_django import Settings
from school import anonymizers
from school.models import Enrollment, Grade, Scholar, Student

from django_lgpd import personal_data
from django_lgpd.checks import check_personal_data
from django_lgpd.testing import assert_all_fields_classified


def check(model: type[models.Model]) -> list[tuple[str | None, str]]:
    """Run the checks, and return what they say about one model.

    Leave out lgpd.W003 and lgpd.W004: the models these tests define have no purpose and no
    origin. tests/test_purposes.py and tests/test_reports.py cover them.
    """
    messages: list[CheckMessage] = run_checks(tags=["lgpd"])
    return [
        (message.id, message.msg)
        for message in messages
        if message.obj is model and message.id not in {"lgpd.W003", "lgpd.W004"}
    ]


def test_project_with_everything_declared_has_no_messages() -> None:
    assert run_checks(tags=["lgpd"]) == []
    assert_all_fields_classified()


# E001


def test_unclassified_field(load_only: LoadOnly) -> None:
    class Order(models.Model):
        user = models.ForeignKey(User, on_delete=models.CASCADE)
        name = models.TextField()
        paid = models.BooleanField()
        phone = models.TextField()

        class Meta:
            app_label = "school"

        class PersonalData:
            subject = "user"
            fields = {"name": anonymizers.NAME}
            not_personal = ["paid"]

    load_only(Order)

    assert check(Order) == [("lgpd.E001", "The field 'phone' is not classified.")]
    with pytest.raises(AssertionError, match=r"school\.Order: \(lgpd\.E001\) The field 'phone'"):
        assert_all_fields_classified()


def test_unclassified_field_of_a_registered_model(registry: None) -> None:
    personal_data._registered.pop(User)
    personal_data.register(User, subject="self", fields={"email": anonymizers.EMAIL})

    assert ("lgpd.E001", "The field 'username' is not classified.") in check(User)


def test_field_of_the_parent_table_is_reported_only_there(load_only: LoadOnly) -> None:
    class Parent(models.Model):
        user = models.ForeignKey(User, on_delete=models.CASCADE)
        phone = models.TextField()

        class Meta:
            app_label = "school"

        class PersonalData:
            subject = "user"

    class Child(Parent):
        reason = models.TextField()

        class Meta:
            app_label = "school"

    load_only(Parent, Child)

    assert check(Parent) == [("lgpd.E001", "The field 'phone' is not classified.")]
    assert check(Child) == [("lgpd.E001", "The field 'reason' is not classified.")]


@pytest.mark.parametrize(
    ("key", "reported"),
    [
        (models.BigAutoField(primary_key=True), False),
        (models.UUIDField(primary_key=True), False),
        (models.OneToOneField(User, primary_key=True, on_delete=models.CASCADE), False),
        (models.CharField(primary_key=True, max_length=14), True),
        (models.IntegerField(primary_key=True), True),
    ],
)
def test_primary_key_is_classified_unless_it_is_generated(
    load_only: LoadOnly, key: "models.Field[object, object]", reported: bool
) -> None:
    class Customer(models.Model):
        key_field = key
        user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="+")

        class Meta:
            app_label = "school"

        class PersonalData:
            subject = "user"

    load_only(Customer)

    expected = [("lgpd.E001", "The field 'key_field' is not classified.")] if reported else []
    assert check(Customer) == expected


# E002


def test_declared_names_must_be_columns_of_the_model(load_only: LoadOnly) -> None:
    class Parent(models.Model):
        user = models.ForeignKey(User, on_delete=models.CASCADE)
        phone = models.TextField()
        groups = models.ManyToManyField(Group)

        class Meta:
            app_label = "school"

        class PersonalData:
            subject = "user"
            fields = {"phone": anonymizers.TEXT, "phnoe": anonymizers.TEXT}
            not_personal = ["phone", "groups"]

    class Child(Parent):
        class Meta:
            app_label = "school"

        class PersonalData:
            fields = {"phone": anonymizers.TEXT}

    load_only(Parent, Child)

    assert check(Parent) == [
        (
            "lgpd.E002",
            "The field 'groups' has no column in the table of the model, so it cannot be declared.",
        ),
        ("lgpd.E002", "The declaration names the field 'phnoe', which does not exist."),
        ("lgpd.E002", "The field 'phone' is in both 'fields' and 'not_personal'."),
    ]
    assert check(Child) == [
        ("lgpd.E002", "The field 'phone' is in the table of school.Parent. Declare it there.")
    ]


def test_foreign_key_can_be_declared(registry: None) -> None:
    personal_data.register(
        Enrollment, subject="student__user", fields={"student": anonymizers.TEXT}
    )

    assert check(Enrollment) == []


# E003


def test_invalid_subject_path(registry: None) -> None:
    personal_data.register(Enrollment, subject="student__usr", fields={})

    assert check(Enrollment) == [
        (
            "lgpd.E003",
            "The subject path 'student__usr' is invalid: school.Student has no field 'usr'.",
        )
    ]


# W001


def test_undeclared_model_that_leads_to_the_subject(load_only: LoadOnly) -> None:
    class Order(models.Model):
        paid = models.BooleanField()
        user = models.ForeignKey(User, on_delete=models.CASCADE)

        class Meta:
            app_label = "school"

    # The subject model counts even when it is not declared.
    personal_data._registered.pop(User)
    load_only(Order)

    assert check(Order) == [
        (
            "lgpd.W001",
            "The field 'user' leads to auth.User, but the model does not declare "
            "its personal data.",
        )
    ]


def test_undeclared_model_that_leads_to_a_declared_one(registry: None) -> None:
    assert check(Enrollment) == [
        (
            "lgpd.W001",
            "The field 'student' leads to school.Student, but the model does not declare "
            "its personal data.",
        )
    ]


def test_undeclared_subject_model(registry: None) -> None:
    personal_data._registered.pop(User)

    assert check(User) == [
        ("lgpd.W001", "The model of the data subject does not declare its personal data.")
    ]


def test_models_that_cannot_lead_to_one_person_are_not_reported(load_only: LoadOnly) -> None:
    class Team(models.Model):
        members = models.ManyToManyField(User)

        class Meta:
            app_label = "school"

    class StudentProxy(Student):
        class Meta:
            app_label = "school"
            proxy = True

    load_only(Student, Team, StudentProxy)

    assert check(Team) == []
    assert check(StudentProxy) == []


def test_subject_model_in_the_settings_is_used(registry: None, settings: Settings) -> None:
    settings.LGPD = {"SUBJECT_MODEL": "school.Student"}

    assert [id for id, _ in check(Grade)] == ["lgpd.E003"]
    assert [id for id, _ in check(Scholar)] == ["lgpd.E003"]


# W002


def small_agent_warnings() -> list[str]:
    return [str(message) for message in run_checks(tags=["lgpd"]) if message.id == "lgpd.W002"]


def test_small_agent_with_sensitive_data(settings: Settings) -> None:
    settings.LGPD = {"SMALL_AGENT": True}

    assert small_agent_warnings() == [
        "?: (lgpd.W002) LGPD['SMALL_AGENT'] is True, and sensitive fields are declared in "
        "school.Student.\n"
        "\tHINT: Under Res. CD/ANPD 2/2022, arts. 3 and 4, processing sensitive data is high "
        "risk when it is also large scale or may significantly affect the rights of the data "
        "subjects. A small agent with high-risk processing loses the differentiated treatment "
        "of the resolution, including the doubled deadlines. If that is the case, set "
        "SMALL_AGENT to False. If not, add lgpd.W002 to SILENCED_SYSTEM_CHECKS."
    ]


def test_agent_that_is_not_small(settings: Settings) -> None:
    settings.LGPD = {"SMALL_AGENT": False}
    assert small_agent_warnings() == []


def test_small_agent_without_sensitive_data(registry: None, settings: Settings) -> None:
    settings.LGPD = {"SMALL_AGENT": True}
    declaration = personal_data._declared[Student]
    personal_data._declared[Student] = replace(declaration, sensitive=frozenset())

    assert small_agent_warnings() == []


def test_small_agent_warning_only_for_the_apps_checked(settings: Settings) -> None:
    settings.LGPD = {"SMALL_AGENT": True}

    def w002(label: str) -> list[CheckMessage]:
        found = check_personal_data([apps.get_app_config(label)])
        return [message for message in found if message.id == "lgpd.W002"]

    assert w002("auth") == []
    assert len(w002("school")) == 1


# Selection of apps


def test_only_the_selected_apps_are_checked(registry: None) -> None:
    personal_data._registered.pop(User)

    messages = check_personal_data([apps.get_app_config("school")])

    assert [message.obj for message in messages] == [Enrollment]
    assert check_personal_data([apps.get_app_config("contenttypes")]) == []
