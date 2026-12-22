from typing import Any

from django.db import models

from django_lgpd import Sensitive
from school import anonymizers


class Person(models.Model):
    cpf = models.CharField(max_length=14)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        abstract = True

    class PersonalData:
        fields = {"cpf": anonymizers.CPF}
        not_personal = ["created_at"]


class Student(Person):
    user = models.OneToOneField("auth.User", on_delete=models.CASCADE)
    disability = models.CharField(max_length=100, blank=True)

    class PersonalData:
        subject = "user"
        origin = "Informed by the family at enrollment."
        fields = {"disability": Sensitive(anonymizers.TEXT)}


class Scholar(Student):
    """Has its own table, linked to the one of Student."""

    reason = models.CharField(max_length=100)

    class PersonalData:
        fields = {"reason": anonymizers.TEXT}


class Enrollment(models.Model):
    student = models.ForeignKey(Student, on_delete=models.CASCADE)


class VisibleManager(models.Manager[Any]):
    def get_queryset(self) -> models.QuerySet[Any]:
        return super().get_queryset().filter(deleted=False)


class Grade(models.Model):
    """Two relations away from the person, and with a manager that hides rows."""

    enrollment = models.ForeignKey(Enrollment, on_delete=models.CASCADE)
    comment = models.CharField(max_length=100)
    deleted = models.BooleanField(default=False)

    objects = VisibleManager()

    class Meta:
        base_manager_name = "objects"

    class PersonalData:
        subject = "enrollment__student__user"
        origin = "Written by the teacher."
        fields = {"comment": anonymizers.TEXT}
        not_personal = ["deleted"]
