from collections.abc import Iterator
from typing import Any

import pytest
from django.apps import apps
from django.contrib.auth.models import AnonymousUser, User
from django.core.exceptions import ImproperlyConfigured
from django.db import models
from django.test.utils import isolate_apps, override_settings
from django.utils.functional import SimpleLazyObject
from pytest_django import Settings
from school import anonymizers
from school.models import Enrollment, Grade, Scholar, Student

from django_lgpd import Sensitive, anon, personal_data


@pytest.fixture
def registry(monkeypatch: pytest.MonkeyPatch) -> None:
    """Let a test change the registry, and undo it at the end."""
    monkeypatch.setattr(personal_data, "_declared", dict(personal_data._declared))
    monkeypatch.setattr(personal_data, "_registered", dict(personal_data._registered))


@pytest.fixture
def isolated() -> Iterator[None]:
    """Let a test define models that the other tests do not see."""
    with isolate_apps("school"):
        yield


def load_only(monkeypatch: pytest.MonkeyPatch, *found: type[models.Model]) -> None:
    monkeypatch.setattr(apps, "get_models", lambda: list(found))
    personal_data.load()


def create_person(name: str) -> User:
    user = User.objects.create(username=name)
    enrollment = Enrollment.objects.create(student=Student.objects.create(user=user, cpf=name))
    Grade.objects.create(enrollment=enrollment, comment=f"{name} 1")
    Grade.objects.create(enrollment=enrollment, comment=f"{name} 2", deleted=True)
    return user


# What the registry lists


def test_registry_lists_the_declaration_of_a_model() -> None:
    declaration = personal_data.get(Grade)

    assert declaration in personal_data.declarations()
    assert declaration.model is Grade
    assert declaration.subject == "enrollment__student__user"
    assert declaration.fields == {"comment": anonymizers.TEXT}
    assert declaration.not_personal == {"deleted"}
    assert declaration.sensitive == frozenset()


def test_every_declared_model_is_listed_once() -> None:
    listed = [declaration.model for declaration in personal_data.declarations()]

    assert sorted(model.__name__ for model in listed) == ["Grade", "Scholar", "Student", "User"]


def test_model_registered_in_lgpd_py_is_like_any_other() -> None:
    declaration = personal_data.get("auth.User")

    assert declaration in personal_data.declarations()
    assert declaration.model is User
    assert declaration.subject == "self"
    assert declaration.fields["email"] is anonymizers.EMAIL
    assert "is_staff" in declaration.not_personal


def test_fields_of_an_abstract_base_are_added() -> None:
    declaration = personal_data.get(Student)

    assert declaration.fields == {"cpf": anonymizers.CPF, "disability": anonymizers.TEXT}
    assert declaration.sensitive == {"disability"}
    assert declaration.not_personal == {"created_at"}


def test_model_with_its_own_table_lists_only_the_fields_of_that_table() -> None:
    declaration = personal_data.get(Scholar)

    assert declaration.subject == "user"
    assert declaration.fields == {"reason": anonymizers.TEXT}
    assert declaration.not_personal == frozenset()


def test_model_without_a_declaration() -> None:
    with pytest.raises(LookupError, match=r"school\.Enrollment does not declare"):
        personal_data.get(Enrollment)


@pytest.mark.usefixtures("registry")
def test_registry_survives_a_change_of_installed_apps() -> None:
    before = {declaration.model for declaration in personal_data.declarations()}

    with override_settings(
        INSTALLED_APPS=[
            "django.contrib.auth",
            "django.contrib.contenttypes",
            "django.contrib.sessions",
            "django_lgpd",
            "school",
        ]
    ):
        assert {declaration.model for declaration in personal_data.declarations()} == before


# Inheritance


@pytest.mark.usefixtures("registry", "isolated")
@pytest.mark.parametrize("explicit", [False, True])
def test_newest_class_decides_how_a_field_is_classified(
    monkeypatch: pytest.MonkeyPatch, explicit: bool
) -> None:
    class Base(models.Model):
        first = models.TextField()
        second = models.TextField()
        third = models.TextField()

        class Meta:
            abstract = True

        class PersonalData:
            subject = "wrong"
            fields = {"first": Sensitive(anonymizers.TEXT), "third": anonymizers.TEXT}
            not_personal = ["second"]

    # With and without "class PersonalData(Base.PersonalData)", the result is the same.
    parent: Any = Base.PersonalData if explicit else object

    class Child(Base):
        third = None  # type: ignore[assignment]
        user = models.ForeignKey(User, on_delete=models.CASCADE)

        class Meta:
            app_label = "school"

        class PersonalData(parent):  # type: ignore[misc]
            subject = "user"
            fields = {"second": anonymizers.NAME}
            not_personal = ["first"]

    load_only(monkeypatch, Child)
    declaration = personal_data.get(Child)

    assert declaration.subject == "user"
    assert declaration.fields == {"second": anonymizers.NAME}
    assert declaration.sensitive == frozenset()
    assert declaration.not_personal == {"first"}


@pytest.mark.usefixtures("registry", "isolated")
def test_field_in_both_lists_of_one_class_is_kept_for_the_check(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class Confused(models.Model):
        name = models.TextField()

        class Meta:
            app_label = "school"

        class PersonalData:
            subject = "user"
            fields = {"name": anonymizers.NAME}
            not_personal = ["name"]

    load_only(monkeypatch, Confused)

    assert "name" in personal_data.get(Confused).fields
    assert "name" in personal_data.get(Confused).not_personal


# The rows of a person


@pytest.mark.django_db
def test_rows_across_two_relations_belong_to_one_person_only() -> None:
    ana, bia = create_person("ana"), create_person("bia")
    rows_for = personal_data.get(Grade).rows_for

    assert sorted(rows_for(ana).values_list("comment", flat=True)) == ["ana 1", "ana 2"]
    assert sorted(rows_for(bia).values_list("comment", flat=True)) == ["bia 1", "bia 2"]


@pytest.mark.django_db
def test_rows_hidden_by_a_manager_are_included() -> None:
    ana = create_person("ana")

    assert Grade.objects.count() == 1
    assert personal_data.get(Grade).rows_for(ana).count() == 2


@pytest.mark.django_db
def test_rows_of_the_subject_model_itself() -> None:
    ana, _ = create_person("ana"), create_person("bia")

    assert list(personal_data.get("auth.User").rows_for(ana)) == [ana]


@pytest.mark.django_db
def test_rows_of_a_model_that_inherits_the_path() -> None:
    ana, bia = User.objects.create(username="ana"), User.objects.create(username="bia")
    scholar = Scholar.objects.create(user=ana, reason="x")
    Scholar.objects.create(user=bia, reason="y")

    assert list(personal_data.get(Scholar).rows_for(ana)) == [scholar]


@pytest.mark.django_db
def test_lazy_request_user_is_accepted() -> None:
    ana = create_person("ana")

    lazy: Any = SimpleLazyObject(lambda: ana)

    assert personal_data.get(Student).rows_for(lazy).count() == 1


@pytest.mark.django_db
@pytest.mark.parametrize("model", ["auth.User", "school.Student"])
def test_object_of_another_model_is_refused(model: str) -> None:
    student = Student.objects.get(user=create_person("ana"))

    with pytest.raises(TypeError, match=r"instance of auth\.User, not Student"):
        personal_data.get(model).rows_for(student)


def test_anonymous_user_is_refused() -> None:
    anonymous: Any = AnonymousUser()

    with pytest.raises(TypeError, match="not AnonymousUser"):
        personal_data.get(Student).rows_for(anonymous)


@pytest.mark.usefixtures("registry", "isolated")
def test_person_without_a_primary_key_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    class Note(models.Model):
        user = models.ForeignKey(User, null=True, on_delete=models.SET_NULL)

        class Meta:
            app_label = "school"

        class PersonalData:
            subject = "user"

    load_only(monkeypatch, Note)

    # Without the check, this would find the rows where user is NULL.
    with pytest.raises(ValueError, match="no primary key"):
        personal_data.get(Note).rows_for(User())


@pytest.mark.django_db
@pytest.mark.usefixtures("registry")
def test_subject_model_can_be_another_model(settings: Settings) -> None:
    ana = Student.objects.get(user=create_person("ana"))
    create_person("bia")
    settings.LGPD = {"SUBJECT_MODEL": "school.Student"}
    personal_data.register(Enrollment, subject="student", fields={})

    assert [row.student for row in personal_data.get(Enrollment).rows_for(ana)] == [ana]


@pytest.mark.django_db
@pytest.mark.usefixtures("registry")
def test_path_can_follow_a_one_to_one_relation_backwards(settings: Settings) -> None:
    ana, _ = create_person("ana"), create_person("bia")
    settings.LGPD = {"SUBJECT_MODEL": "school.Student"}
    personal_data._registered.clear()
    personal_data.register(User, subject="student", fields={})

    student = Student.objects.get(user=ana)

    assert list(personal_data.get(User).rows_for(student)) == [ana]


# Invalid paths


@pytest.mark.usefixtures("registry")
@pytest.mark.parametrize(
    ("subject", "message"),
    [
        ("student__usr", r"school\.Student has no field 'usr'"),
        ("grade__enrollment__student__user", "'grade' is not a ForeignKey"),
        ("student__user__groups", "'groups' is not a ForeignKey"),
        ("student__cpf", "'cpf' is not a ForeignKey"),
        ("student", r"leads to school\.Student, not to auth\.User"),
        ("self", r"leads to school\.Enrollment, not to auth\.User"),
    ],
)
def test_path_must_lead_each_row_to_one_person(subject: str, message: str) -> None:
    personal_data.register(Enrollment, subject=subject, fields={})

    with pytest.raises(ImproperlyConfigured, match=message):
        personal_data.get(Enrollment).rows_for(User(pk=1))


# Invalid declarations


@pytest.mark.usefixtures("registry")
@pytest.mark.parametrize(
    ("attributes", "message"),
    [
        ({"subject": ""}, "subject must be a path"),
        ({"subject": None}, "subject must be a path"),
        ({"fields": ["student"]}, "fields must be a dictionary"),
        ({"fields": {"student": anon.Anonymizer}}, "'student' needs an Anonymizer instance"),
        ({"not_personal": "student"}, "not_personal must be a list"),
    ],
)
def test_malformed_declaration_is_refused(attributes: dict[str, Any], message: str) -> None:
    valid: dict[str, Any] = {"subject": "student__user", "fields": {}}

    with pytest.raises(ImproperlyConfigured, match=rf"school\.Enrollment: {message}"):
        personal_data.register(Enrollment, **valid | attributes)


def test_sensitive_needs_an_anonymizer() -> None:
    wrong: Any = "cpf"

    with pytest.raises(TypeError, match="needs an Anonymizer instance"):
        Sensitive(wrong)


@pytest.mark.usefixtures("registry", "isolated")
def test_misspelled_attribute_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    class Misspelled(models.Model):
        class Meta:
            app_label = "school"

        class PersonalData:
            subjct = "user"

    with pytest.raises(ImproperlyConfigured, match=r"unknown attribute .*: 'subjct'"):
        load_only(monkeypatch, Misspelled)


@pytest.mark.usefixtures("registry", "isolated")
def test_declaration_without_a_subject_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    class Lost(models.Model):
        class Meta:
            app_label = "school"

        class PersonalData:
            not_personal = ["created_at"]

    with pytest.raises(ImproperlyConfigured, match="subject must be a path"):
        load_only(monkeypatch, Lost)


@pytest.mark.usefixtures("registry", "isolated")
def test_declaration_must_be_a_class(monkeypatch: pytest.MonkeyPatch) -> None:
    class NotAClass(models.Model):
        PersonalData = {"subject": "user"}

        class Meta:
            app_label = "school"

    with pytest.raises(ImproperlyConfigured, match="PersonalData must be a class"):
        load_only(monkeypatch, NotAClass)


@pytest.mark.usefixtures("registry")
@pytest.mark.parametrize("model", ["auth.User", "school.Student"])
def test_second_declaration_is_refused(model: str) -> None:
    with pytest.raises(ImproperlyConfigured, match="already declares"):
        personal_data.register(model, subject="self", fields={})


@pytest.mark.usefixtures("registry", "isolated")
def test_proxy_uses_the_declaration_of_its_model(monkeypatch: pytest.MonkeyPatch) -> None:
    class Plain(Student):
        class Meta:
            app_label = "school"
            proxy = True

    class Declared(Student):
        class Meta:
            app_label = "school"
            proxy = True

        class PersonalData:
            fields = {"cpf": anonymizers.TEXT}

    load_only(monkeypatch, Student, Plain)

    assert personal_data.get(Plain) is personal_data.get(Student)
    assert {declaration.model for declaration in personal_data.declarations()} == {Student, User}
    with pytest.raises(ImproperlyConfigured, match="is a proxy"):
        load_only(monkeypatch, Declared)
    with pytest.raises(ImproperlyConfigured, match="is a proxy"):
        personal_data.register(Plain, subject="user", fields={})


@pytest.mark.parametrize("label", ["school.Nobody", "Student", 1])
def test_subject_model_must_exist(settings: Settings, label: object) -> None:
    settings.LGPD = {"SUBJECT_MODEL": label}

    with pytest.raises(ImproperlyConfigured, match=r"LGPD\['SUBJECT_MODEL'\] must be the label"):
        personal_data.get_subject_model()


def test_replaced_user_model_is_refused(settings: Settings) -> None:
    settings.LGPD = {"SUBJECT_MODEL": "auth.User"}
    settings.AUTH_USER_MODEL = "school.Student"

    with pytest.raises(ImproperlyConfigured, match="must be the label of an installed model"):
        personal_data.get_subject_model()
