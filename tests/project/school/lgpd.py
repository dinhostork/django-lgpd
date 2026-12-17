from django_lgpd import personal_data
from school import anonymizers

personal_data.register(
    "auth.User",
    subject="self",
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
