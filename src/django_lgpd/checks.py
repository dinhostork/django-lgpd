"""System checks for the personal data declarations and the purposes.

See docs/adr/0002, docs/adr/0005 and docs/adr/0009.
"""

from collections.abc import Collection, Iterator
from itertools import chain
from typing import Any

from django.apps import AppConfig, apps
from django.core.checks import CheckMessage, Error, Warning
from django.core.exceptions import FieldDoesNotExist
from django.db.models import AutoField, Field, Model, UUIDField

from django_lgpd import conf, personal_data, purposes
from django_lgpd.personal_data import Declaration

AppConfigs = Collection[AppConfig] | None


def check_personal_data(app_configs: AppConfigs, **kwargs: Any) -> list[CheckMessage]:
    return [
        *unclassified_fields(app_configs),
        *chain.from_iterable(map(_invalid_names, _declarations(app_configs))),
        *chain.from_iterable(map(_invalid_subject, _declarations(app_configs))),
        *_undeclared_models(app_configs),
        *_small_agent_with_sensitive_data(app_configs),
        *_without_origin(app_configs),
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


def _small_agent_with_sensitive_data(app_configs: AppConfigs) -> Iterator[CheckMessage]:
    if not conf.is_small_agent():
        return
    labels = [d.model._meta.label for d in _declarations(app_configs) if d.sensitive]
    if labels:
        yield Warning(
            f"LGPD['SMALL_AGENT'] is True, and sensitive fields are declared in "
            f"{', '.join(labels)}.",
            hint=(
                "Under Res. CD/ANPD 2/2022, arts. 3 and 4, processing sensitive data is high risk "
                "when it is also large scale or may significantly affect the rights of the data "
                "subjects. A small agent with high-risk processing loses the differentiated "
                "treatment of the resolution, including the doubled deadlines. If that is the "
                "case, set SMALL_AGENT to False. If not, add lgpd.W002 to "
                "SILENCED_SYSTEM_CHECKS."
            ),
            id="lgpd.W002",
        )


def _without_origin(app_configs: AppConfigs) -> Iterator[CheckMessage]:
    for declaration in _declarations(app_configs):
        if declaration.fields and not declaration.origin:
            yield Warning(
                "The declaration does not say where the personal data comes from.",
                hint=(
                    "Add 'origin' to it, such as \"Informed by the student at enrollment\". The "
                    "answer to an access request must state the origin of the data (art. 19, II)."
                ),
                obj=declaration.model,
                id="lgpd.W004",
            )


def check_purposes(app_configs: AppConfigs, **kwargs: Any) -> list[CheckMessage]:
    return [
        *_invalid_references(app_configs),
        *_sensitive_without_basis(app_configs),
        *_unused_fields(app_configs),
        *_without_criteria(app_configs),
    ]


def _invalid_references(app_configs: AppConfigs) -> Iterator[CheckMessage]:
    for definition in purposes.registered():
        for reference in definition.fields:
            model, _, problem = _resolve(reference)
            # A missing model belongs to no app, so only a check of the whole project reports it.
            if problem and (app_configs is None or (model and _selected(model, app_configs))):
                yield Error(problem, obj=definition, id="lgpd.E005")


def _sensitive_without_basis(app_configs: AppConfigs) -> Iterator[CheckMessage]:
    for definition in purposes.registered():
        if definition.sensitive_basis:
            continue
        sensitive = []
        for reference in definition.fields:
            model, name, problem = _resolve(reference)
            if problem or model is None:
                continue
            if not (app_configs is None or _selected(model, app_configs)):
                continue
            if name in personal_data.get(model).sensitive:
                sensitive.append(reference)
        if sensitive:
            yield Error(
                f"The purpose uses sensitive data in {', '.join(map(repr, sensitive))}, "
                "but has no sensitive_basis.",
                hint=(
                    "Add sensitive_basis with a basis from art. 11, such as "
                    "SensitiveBasis.CONSENT. The bases of art. 7 do not cover sensitive data."
                ),
                obj=definition,
                id="lgpd.E004",
            )


def _unused_fields(app_configs: AppConfigs) -> Iterator[CheckMessage]:
    used = set()
    for definition in purposes.registered():
        for reference in definition.fields:
            model, name, problem = _resolve(reference)
            if not problem:
                used.add((model, name))
    for declaration in _declarations(app_configs):
        columns = {field.name for field in declaration.model._meta.local_concrete_fields}
        # A name that is not a column is already reported as lgpd.E002.
        for name in sorted(declaration.fields.keys() & columns):
            if (declaration.model, name) not in used:
                yield Warning(
                    f"The personal field {name!r} is not used by any purpose.",
                    hint=(
                        "Add it to the fields of a purpose with purposes.register() in lgpd.py. "
                        "If no purpose needs it, consider not keeping it."
                    ),
                    obj=declaration.model,
                    id="lgpd.W003",
                )


def _without_criteria(app_configs: AppConfigs) -> Iterator[CheckMessage]:
    for definition in purposes.registered():
        models = [_resolve(reference)[0] for reference in definition.fields]
        selected = app_configs is None or any(m and _selected(m, app_configs) for m in models)
        if selected and not definition.criteria:
            yield Warning(
                "The purpose has no criteria.",
                hint=(
                    "Add 'criteria' to purposes.register(), with the criteria that the processing "
                    "follows, such as how long the data is kept. The answer to an access request "
                    "must state them (art. 19, II)."
                ),
                obj=definition,
                id="lgpd.W005",
            )


def _resolve(reference: str) -> tuple[type[Model] | None, str, str | None]:
    """Find the model whose table has the field of a purpose.

    Return that model, the name of the field, and why the reference is invalid, or ``None``.
    """
    label, name = reference.rsplit(".", 1)
    try:
        model = apps.get_model(label)
    except LookupError:
        return None, name, f"The field {reference!r} is in {label!r}, which is not installed."
    try:
        field: Any = model._meta.get_field(name)
    except FieldDoesNotExist:
        return model, name, f"The field {reference!r} does not exist."
    # An inherited field is in the table of the parent.
    owner: Any = field.model._meta.concrete_model if field.concrete else model
    try:
        declaration = personal_data.get(owner)
    except LookupError as error:
        return owner, field.name, f"The field {reference!r} cannot be used: {error}"
    if field.name in declaration.fields:
        return owner, field.name, None
    if field.name in declaration.not_personal:
        problem = f"The field {reference!r} is in 'not_personal'. A purpose lists personal fields."
    else:
        problem = f"The field {reference!r} is not in the 'fields' of {owner._meta.label}."
    return owner, field.name, problem


def _declarations(app_configs: AppConfigs) -> list[Declaration]:
    return [d for d in personal_data.declarations() if _selected(d.model, app_configs)]


def _selected(model: type[Model], app_configs: AppConfigs) -> bool:
    return app_configs is None or model._meta.app_config in app_configs
