"""What the project holds about one person, for art. 19 of the LGPD. See docs/adr/0009."""

from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from django.db.models import Model
from django.utils import timezone

from django_lgpd import personal_data, purposes
from django_lgpd.bases import LegalBasis, SensitiveBasis
from django_lgpd.checks import _resolve


@dataclass(frozen=True)
class DataKind:
    """A kind of data that exists about a person, without the values."""

    model: str  # As "app_label.Model".
    name: str
    fields: Mapping[str, str]  # The name of each personal field, and its verbose name.
    sensitive: tuple[str, ...]


@dataclass(frozen=True)
class ModelData(DataKind):
    """The personal data of a person in one model."""

    origin: str  # Empty if the project did not declare it.
    # The declared fields of each row. A relation is a key, and a file is its path.
    rows: tuple[Mapping[str, Any], ...]


@dataclass(frozen=True)
class PurposeInfo:
    """A purpose that uses data in the report."""

    key: str
    name: str
    basis: LegalBasis
    sensitive_basis: SensitiveBasis | None
    criteria: str  # Empty if the project did not declare them.
    fields: tuple[str, ...]  # Only those in the report, as "app_label.Model.field".


@dataclass(frozen=True)
class AccessReport:
    """The full statement of art. 19, II. It is not stored: delivering it is up to the project."""

    generated_at: datetime
    subject: str  # The primary key, as text.
    data: tuple[ModelData, ...]
    purposes: tuple[PurposeInfo, ...]
    # What the package itself holds: the columns of ConsentRecord and SubjectRequest.
    consents: tuple[Mapping[str, Any], ...]
    requests: tuple[Mapping[str, Any], ...]
    # What art. 19, II asks for and the project did not declare. Complete it before delivery.
    missing: tuple[str, ...]

    @property
    def has_records(self) -> bool:
        """Whether there is any data. Requests do not count, as this one is always there."""
        return bool(self.data or self.consents)


def _summary(person: Model) -> tuple[DataKind, ...]:
    return tuple(
        DataKind(**_kind(declaration))
        for declaration in _with_fields()
        if declaration.rows_for(person).exists()
    )


def _build(person: Model) -> AccessReport:
    from django_lgpd.models import ConsentRecord, SubjectRequest

    subject = str(personal_data._subject_pk(person))
    data = []
    for declaration in _with_fields():
        rows = tuple(declaration.rows_for(person).order_by("pk").values(*declaration.fields))
        if rows:
            data.append(ModelData(**_kind(declaration), origin=declaration.origin, rows=rows))
    used = _purposes(data)
    return AccessReport(
        generated_at=timezone.now(),
        subject=subject,
        data=tuple(data),
        purposes=used,
        consents=tuple(
            ConsentRecord.objects.filter(subject=subject).values(
                "created_at", "action", "purpose", "text_version", "ip_address", "user_agent"
            )
        ),
        requests=tuple(
            SubjectRequest.objects.filter(subject=subject)
            .order_by("received_at", "pk")
            .values(
                "received_at",
                "kind",
                "status",
                "requested_by",
                "due_at",
                "closed_at",
                "refusal_reason",
            )
        ),
        missing=tuple(_missing(data, used)),
    )


def _with_fields() -> list[personal_data.Declaration]:
    return [declaration for declaration in personal_data.declarations() if declaration.fields]


def _kind(declaration: personal_data.Declaration) -> dict[str, Any]:
    meta = declaration.model._meta
    return {
        "model": meta.label,
        "name": str(meta.verbose_name),
        "fields": {
            name: str(getattr(meta.get_field(name), "verbose_name", name))
            for name in declaration.fields
        },
        "sensitive": tuple(sorted(declaration.sensitive)),
    }


def _field_names(data: list[ModelData] | tuple[ModelData, ...]) -> list[str]:
    return [f"{kind.model}.{name}" for kind in data for name in kind.fields]


def _purposes(data: list[ModelData]) -> tuple[PurposeInfo, ...]:
    present = set(_field_names(data))
    found = []
    for definition in purposes.registered():
        # A purpose may name an inherited field, which is in the table of the parent.
        owners = [_resolve(reference)[:2] for reference in definition.fields]
        fields = {f"{model._meta.label}.{name}" for model, name in owners if model} & present
        if fields:
            found.append(
                PurposeInfo(
                    key=definition.key,
                    name=definition.name,
                    basis=definition.basis,
                    sensitive_basis=definition.sensitive_basis,
                    criteria=definition.criteria,
                    fields=tuple(sorted(fields)),
                )
            )
    return tuple(found)


def _missing(data: list[ModelData], used: tuple[PurposeInfo, ...]) -> Iterator[str]:
    for kind in data:
        if not kind.origin:
            yield f"{kind.model} has no origin."
    for purpose in used:
        if not purpose.criteria:
            yield f"Purpose {purpose.key!r} has no criteria."
    with_purpose = {name for purpose in used for name in purpose.fields}
    for name in _field_names(data):
        if name not in with_purpose:
            yield f"{name} has no purpose."
