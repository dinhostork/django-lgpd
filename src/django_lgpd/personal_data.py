"""The registry of models that hold personal data. See docs/adr/0002."""

from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any

from django.apps import apps
from django.core.exceptions import FieldDoesNotExist, ImproperlyConfigured
from django.db.models import Model, QuerySet
from django.utils.module_loading import autodiscover_modules

from django_lgpd.anon import Anonymizer, Sensitive
from django_lgpd.conf import get_subject_label

ATTRIBUTES = {"subject", "fields", "not_personal", "origin"}


# Compared by identity: there is one declaration for each model.
@dataclass(frozen=True, eq=False)
class Declaration:
    """What a project declared about the personal data of one model."""

    model: type[Model]
    subject: str
    fields: Mapping[str, Anonymizer]
    sensitive: frozenset[str]
    not_personal: frozenset[str]
    origin: str = ""  # Where the data comes from (art. 19, II). Empty if not declared.

    def rows_for(self, person: Model) -> QuerySet[Any]:
        """Return the rows of this model that belong to one person, and to nobody else."""
        # Without a primary key, Django would look for NULL and find rows linked to nobody.
        value = _subject_pk(person)
        key = get_subject_model()._meta.pk.name
        problem = self.subject_problem()
        if problem:
            raise ImproperlyConfigured(f"{self.model._meta.label}: {problem}")
        lookup = key if self.subject == "self" else f"{self.subject}__{key}"
        # Not a manager, because a manager may hide rows, such as soft-deleted ones.
        return QuerySet(self.model).filter(**{lookup: value})

    def subject_problem(self) -> str | None:
        """Say why the subject path is invalid, or return ``None``.

        Each step must lead to a single row, so that no row belongs to two people.
        """
        subject_model = get_subject_model()
        model: Any = self.model
        for name in [] if self.subject == "self" else self.subject.split("__"):
            try:
                field = model._meta.get_field(name)
            except FieldDoesNotExist:
                reason = f"{model._meta.label} has no field {name!r}"
                break
            if not (field.many_to_one or field.one_to_one) or not field.related_model:
                reason = f"{name!r} is not a ForeignKey or a OneToOneField"
                break
            model = field.related_model
        else:
            if issubclass(model, subject_model):
                return None
            reason = f"it leads to {model._meta.label}, not to {subject_model._meta.label}"
        return f"The subject path {self.subject!r} is invalid: {reason}."


_declared: dict[type[Model], Declaration] = {}  # With an inner class PersonalData.
_registered: dict[type[Model], Declaration] = {}  # With register().


def register(
    model: type[Model] | str,
    *,
    subject: str,
    fields: Mapping[str, Anonymizer | Sensitive],
    not_personal: Collection[str] = (),
    origin: str = "",
) -> None:
    """Declare the personal data of a model that the project cannot edit.

    ``origin`` tells the data subject where the data comes from (art. 19, II).
    """
    model = _get_model(model)
    if model._meta.proxy:
        raise ImproperlyConfigured(_proxy_error(model))
    if model in _registered or _layers(model):
        raise ImproperlyConfigured(f"{model._meta.label} already declares its personal data.")
    attributes = {"subject": subject, "fields": fields, "not_personal": not_personal}
    _registered[model] = _build(model, subject, origin, [attributes])


def declarations() -> tuple[Declaration, ...]:
    """Return every declaration of the project."""
    return (*_declared.values(), *_registered.values())


def get(model: type[Model] | str) -> Declaration:
    """Return the declaration of a model. Raise ``LookupError`` if it has none."""
    model = _get_model(model)
    concrete: Any = model._meta.concrete_model
    declaration = _declared.get(concrete) or _registered.get(concrete)
    if declaration is None:
        raise LookupError(f"{model._meta.label} does not declare its personal data.")
    return declaration


def get_subject_model() -> type[Model]:
    """Return the model that represents the data subject."""
    label = get_subject_label()
    try:
        model = _get_model(label)
    except (AttributeError, LookupError, ValueError) as error:
        raise ImproperlyConfigured(
            f"LGPD['SUBJECT_MODEL'] must be the label of an installed model, not {label!r}."
        ) from error
    concrete: type[Model] = model._meta.concrete_model or model
    return concrete


def _subject_pk(person: Model) -> Any:
    """Return the primary key of a data subject, after checking that it is one."""
    subject_model = get_subject_model()
    if not isinstance(person, subject_model):
        raise TypeError(
            f"Expected an instance of {subject_model._meta.label}, not {type(person).__name__}."
        )
    value = getattr(person, subject_model._meta.pk.attname)
    if value is None:
        raise ValueError("The person has no primary key: not saved yet, or already deleted.")
    return value


def load() -> None:
    """Read the models and the ``lgpd`` module of each app. Safe to call again."""
    get_subject_model()
    _declared.clear()
    for model in apps.get_models():
        layers = _layers(model)
        inherited = {layer for parent in _concrete_parents(model) for layer in _layers(parent)}
        own = [layer for layer in layers if layer not in inherited]
        if model._meta.proxy:
            if own:
                raise ImproperlyConfigured(_proxy_error(model))
        elif layers:
            subject = _newest(layers, "subject", None)
            origin = _newest(layers, "origin", "")
            _declared[model] = _build(model, subject, origin, map(_attributes, own))
    autodiscover_modules("lgpd")


def _get_model(model: type[Model] | str) -> type[Model]:
    if isinstance(model, str):
        model = apps.get_model(model)
    if model._meta.swapped:
        raise LookupError(f"{model._meta.label} was replaced by {model._meta.swapped}.")
    return model


def _proxy_error(model: type[Model]) -> str:
    return f"{model._meta.label} is a proxy. Declare personal data on the model with the table."


def _layers(model: type[Model]) -> list[type]:
    """Return the PersonalData classes of a model and its bases, from the oldest to the newest."""
    layers: list[type] = []
    for base in reversed(model.__mro__):
        declaration = vars(base).get("PersonalData")
        if declaration is None:
            continue
        if not isinstance(declaration, type):
            raise ImproperlyConfigured(f"{model._meta.label}: PersonalData must be a class.")
        for layer in reversed(declaration.__mro__[:-1]):  # Without object.
            if layer not in layers:
                layers.append(layer)
    return layers


def _newest(layers: list[type], name: str, default: object) -> object:
    """Return an attribute that a model inherits from its bases, unlike the fields."""
    return next((vars(layer)[name] for layer in reversed(layers) if name in vars(layer)), default)


def _concrete_parents(model: type[Model]) -> list[type[Model]]:
    return [
        base
        for base in model.__mro__[1:]
        if issubclass(base, Model) and base is not Model and not base._meta.abstract
    ]


def _attributes(layer: type) -> dict[str, Any]:
    return {name: value for name, value in vars(layer).items() if not name.startswith("__")}


def _build(
    model: type[Model], subject: object, origin: object, layers: Iterable[Mapping[str, Any]]
) -> Declaration:
    """Merge the layers. The newest one that names a field decides its classification."""
    label = model._meta.label
    fields: dict[str, Anonymizer] = {}
    sensitive: set[str] = set()
    not_personal: set[str] = set()
    for layer in layers:
        unknown = layer.keys() - ATTRIBUTES
        if unknown:
            raise ImproperlyConfigured(
                f"{label}: unknown attribute in the personal data declaration: "
                f"{', '.join(map(repr, sorted(unknown)))}."
            )
        new_fields = layer.get("fields", {})
        new_not_personal = layer.get("not_personal", ())
        if not isinstance(new_fields, Mapping):
            raise ImproperlyConfigured(f"{label}: fields must be a dictionary.")
        if not isinstance(new_not_personal, (list, tuple, set, frozenset)):
            raise ImproperlyConfigured(f"{label}: not_personal must be a list of field names.")
        for name in {*new_fields, *new_not_personal}:
            fields.pop(name, None)
            sensitive.discard(name)
            not_personal.discard(name)
        for name, value in new_fields.items():
            anonymizer = value.anonymizer if isinstance(value, Sensitive) else value
            if not isinstance(anonymizer, Anonymizer):
                raise ImproperlyConfigured(
                    f"{label}: {name!r} needs an Anonymizer instance, not {value!r}."
                )
            fields[name] = anonymizer
            if isinstance(value, Sensitive):
                sensitive.add(name)
        not_personal.update(new_not_personal)
    # Last, because a misspelled attribute is the likely reason for a missing subject.
    if not isinstance(subject, str) or not subject:
        raise ImproperlyConfigured(f"{label}: subject must be a path, such as 'user'.")
    if not isinstance(origin, str):
        raise ImproperlyConfigured(f"{label}: origin must be a text, not {origin!r}.")
    # Django removes a field inherited from an abstract base when the model sets it to None.
    removed = {name for name in {*fields, *not_personal} if getattr(model, name, ...) is None}
    return Declaration(
        model=model,
        subject=subject,
        fields=MappingProxyType({k: v for k, v in fields.items() if k not in removed}),
        sensitive=frozenset(sensitive - removed),
        not_personal=frozenset(not_personal - removed),
        origin=origin.strip(),
    )
