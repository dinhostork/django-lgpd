"""System checks for the personal data declarations. See docs/adr/0002."""

from collections.abc import Collection, Iterator
from itertools import chain
from typing import Any

from django.apps import AppConfig, apps
from django.core.checks import CheckMessage, Error, Warning
from django.core.exceptions import FieldDoesNotExist
from django.db.models import AutoField, Field, Model, UUIDField

from django_lgpd import personal_data
from django_lgpd.personal_data import Declaration

AppConfigs = Collection[AppConfig] | None


def check_personal_data(app_configs: AppConfigs, **kwargs: Any) -> list[CheckMessage]:
    return [
        *unclassified_fields(app_configs),
        *chain.from_iterable(map(_invalid_names, _declarations(app_configs))),
        *chain.from_iterable(map(_invalid_subject, _declarations(app_configs))),
        *_undeclared_models(app_configs),
    ]


def unclassified_fields(app_configs: AppConfigs = None) -> list[CheckMessage]:
    return [
        Error(
            f"The field {field.name!r} is not classified.",
            hint="Add it to 'fields' or to 'not_personal' in the declaration of the model.",
            obj=declaration.model,
            id="lgpd.E001",
        )
        for declaration in _declarations(app_configs)
        for field in declaration.model._meta.local_concrete_fields
        if _needs_classification(field)
        and field.name not in declaration.fields
        and field.name not in declaration.not_personal
    ]


def _needs_classification(field: "Field[Any, Any]") -> bool:
    # A primary key can be personal, such as a CPF. Generated ones are not.
    generated_key = field.primary_key and isinstance(field, (AutoField, UUIDField))
    return not (field.is_relation or generated_key)


def _invalid_names(declaration: Declaration) -> Iterator[CheckMessage]:
    columns = {field.name for field in declaration.model._meta.local_concrete_fields}
    for name in sorted({*declaration.fields, *declaration.not_personal}):
        if name not in columns:
            message = _why_not_a_column(declaration.model, name)
        elif name in declaration.fields and name in declaration.not_personal:
            message = f"The field {name!r} is in both 'fields' and 'not_personal'."
        else:
            continue
        yield Error(message, obj=declaration.model, id="lgpd.E002")


def _why_not_a_column(model: type[Model], name: str) -> str:
    try:
        field = model._meta.get_field(name)
    except FieldDoesNotExist:
        return f"The declaration names the field {name!r}, which does not exist."
    if field.concrete and not field.many_to_many and field.model is not model:
        parent = field.model._meta.label
        return f"The field {name!r} is in the table of {parent}. Declare it there."
    return f"The field {name!r} has no column in the table of the model, so it cannot be declared."


def _invalid_subject(declaration: Declaration) -> Iterator[CheckMessage]:
    problem = declaration.subject_problem()
    if problem:
        yield Error(problem, obj=declaration.model, id="lgpd.E003")


def _undeclared_models(app_configs: AppConfigs) -> Iterator[CheckMessage]:
    subject_model = personal_data.get_subject_model()
    declared = {declaration.model for declaration in personal_data.declarations()}
    for model in apps.get_models():
        if model._meta.proxy or model in declared or not _selected(model, app_configs):
            continue
        if model is subject_model:
            message = "The model of the data subject does not declare its personal data."
        else:
            relation = _relation_to(model, (subject_model, *declared))
            if relation is None:
                continue
            message = f"{relation}, but the model does not declare its personal data."
        yield Warning(
            message,
            hint=(
                "Add a PersonalData class, or call personal_data.register() in lgpd.py. "
                "If no field is personal, list them all in 'not_personal'."
            ),
            obj=model,
            id="lgpd.W001",
        )


def _relation_to(model: type[Model], targets: tuple[type[Model], ...]) -> str | None:
    """Describe the first relation to a target, among those that a subject path can follow."""
    for field in model._meta.concrete_fields:
        related: Any = field.related_model
        if related and issubclass(related, targets):
            return f"The field {field.name!r} leads to {related._meta.label}"
    return None


def _declarations(app_configs: AppConfigs) -> list[Declaration]:
    return [d for d in personal_data.declarations() if _selected(d.model, app_configs)]


def _selected(model: type[Model], app_configs: AppConfigs) -> bool:
    return app_configs is None or model._meta.app_config in app_configs
