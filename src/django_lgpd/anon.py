from dataclasses import dataclass


class Anonymizer:
    """Base class of the objects that say how a personal field is anonymised."""


@dataclass(frozen=True)
class Sensitive:
    """Mark a field as sensitive personal data (art. 5, II of the LGPD)."""

    anonymizer: Anonymizer

    def __post_init__(self) -> None:
        if not isinstance(self.anonymizer, Anonymizer):
            raise TypeError(f"Sensitive() needs an Anonymizer instance, not {self.anonymizer!r}.")
