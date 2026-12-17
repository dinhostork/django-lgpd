"""The legal bases for processing personal data and sensitive data. See docs/adr/0005."""

from django.db.models import TextChoices
from django.utils.translation import gettext_lazy as _


class LegalBasis(TextChoices):
    """The bases of art. 7, items I to X. The values are stored in the database."""

    CONSENT = "consent", _("Consent (art. 7, I)")
    LEGAL_OBLIGATION = "legal_obligation", _("Legal or regulatory obligation (art. 7, II)")
    PUBLIC_POLICY = "public_policy", _("Public policy, by the public administration (art. 7, III)")
    RESEARCH = "research", _("Studies by a research body (art. 7, IV)")
    CONTRACT = "contract", _("Performance of a contract (art. 7, V)")
    LEGAL_CLAIMS = "legal_claims", _("Exercise of rights in proceedings (art. 7, VI)")
    VITAL_INTEREST = "vital_interest", _("Protection of life or physical safety (art. 7, VII)")
    HEALTH_PROTECTION = "health_protection", _("Health protection (art. 7, VIII)")
    LEGITIMATE_INTEREST = "legitimate_interest", _("Legitimate interest (art. 7, IX)")
    CREDIT_PROTECTION = "credit_protection", _("Credit protection (art. 7, X)")


class SensitiveBasis(TextChoices):
    """The bases of art. 11, items I and II, "a" to "g", for sensitive data.

    The values are stored in the database. Art. 11 has no legitimate interest, no contract
    and no credit protection.
    """

    CONSENT = "consent", _("Specific and highlighted consent (art. 11, I)")
    LEGAL_OBLIGATION = "legal_obligation", _("Legal or regulatory obligation (art. 11, II, a)")
    PUBLIC_POLICY = (
        "public_policy",
        _("Public policy, by the public administration (art. 11, II, b)"),
    )
    RESEARCH = "research", _("Studies by a research body (art. 11, II, c)")
    EXERCISE_OF_RIGHTS = (
        "exercise_of_rights",
        _("Exercise of rights, in a contract or in proceedings (art. 11, II, d)"),
    )
    VITAL_INTEREST = "vital_interest", _("Protection of life or physical safety (art. 11, II, e)")
    HEALTH_PROTECTION = "health_protection", _("Health protection (art. 11, II, f)")
    FRAUD_PREVENTION = (
        "fraud_prevention",
        _("Fraud prevention and security of the data subject (art. 11, II, g)"),
    )
