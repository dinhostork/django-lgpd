from django_lgpd import LegalBasis, SensitiveBasis, personal_data, purposes
from school import anonymizers

personal_data.register(
    "auth.User",
    subject="self",
    origin="Informed by the person when the account was created.",
    fields={
        "username": anonymizers.NAME,
        "first_name": anonymizers.NAME,
        "last_name": anonymizers.NAME,
        "email": anonymizers.EMAIL,
        "password": anonymizers.TEXT,
        "last_login": anonymizers.TEXT,
    },
    not_personal=[
        "is_superuser",
        "is_staff",
        "is_active",
        "date_joined",
    ],
)

# Nothing personal in it, but it links the person to other models.
personal_data.register("school.Enrollment", subject="student__user", fields={})

purposes.register(
    "account",
    name="User account",
    basis=LegalBasis.CONTRACT,
    criteria="Kept while the account exists.",
    fields=[
        "auth.User.username",
        "auth.User.first_name",
        "auth.User.last_name",
        "auth.User.email",
        "auth.User.password",
        "auth.User.last_login",
    ],
)
purposes.register(
    "enrollment",
    name="School enrollment and grades",
    basis=LegalBasis.LEGAL_OBLIGATION,
    criteria="Kept for as long as the education authority requires.",
    fields=["school.Student.cpf", "school.Scholar.reason", "school.Grade.comment"],
)
purposes.register(
    "special-education",
    name="Special education support",
    basis=LegalBasis.LEGAL_OBLIGATION,
    sensitive_basis=SensitiveBasis.LEGAL_OBLIGATION,
    criteria="Read only by the support teachers.",
    fields=["school.Student.disability"],
)
purposes.register(
    "school-news",
    name="School news by email",
    basis=LegalBasis.CONSENT,
    criteria="Used only while the consent is active.",
    fields=["auth.User.email", "auth.User.first_name"],
    texts={
        "2026-11": "I want to receive the school news by email.",
        "2026-12": "I want to receive the school news and event invitations by email.",
    },
)
