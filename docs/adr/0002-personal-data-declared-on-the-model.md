---
status: proposed
date: 2026-12-17
decision-makers: dinhostork
---

# Personal data declared on the model

## Context and Problem Statement

The package needs to know which fields hold personal data, which of them are sensitive, how to reach the data subject from each row, and how to anonymise each field. Where should a project declare this?

## Decision Drivers

* A new field must not go unnoticed: whoever adds it should have to classify it.
* The same declaration feeds access requests, erasure and, later, the record of processing operations.
* Models from other packages, such as `auth.User`, also hold personal data and cannot be edited.

## Considered Options

* An inner `class PersonalData` on the model
* A dictionary in `settings.py`
* Custom field classes, such as `PersonalCharField`
* A generated YAML file checked in CI

## Decision Outcome

We chose "An inner `class PersonalData` on the model", because the classification sits next to the field and appears in the same diff.

```python
class Student(models.Model):
    user = models.OneToOneField("auth.User", on_delete=models.CASCADE)
    cpf = models.CharField(max_length=14)
    disability = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)

    class PersonalData:
        subject = "user"
        fields = {"cpf": anon.CPF(), "disability": Sensitive(anon.Erase())}
        not_personal = ["created_at"]
```

Models the project does not own are declared in `lgpd.py`, with the same attributes:

```python
personal_data.register(
    "auth.User",
    subject="self",
    fields={"email": anon.Email(), "first_name": anon.FirstName()},
    not_personal=["is_active", "date_joined"],
)
```

System checks validate the declaration:

| Check | Meaning |
|---|---|
| `lgpd.E001` | A concrete field of a declared model is in neither `fields` nor `not_personal` |
| `lgpd.E002` | A declared name does not exist, or is in both lists |
| `lgpd.E003` | The `subject` path does not lead to `SUBJECT_MODEL` |
| `lgpd.W001` | A model has a relation to `SUBJECT_MODEL` and no declaration |

Primary keys and relation fields do not need to be classified. `W001` is a warning because only the project can tell whether the related rows hold personal data.

### Consequences

* Good, because `manage.py check` fails in CI when a field is added without classification.
* Good, because there is one source of truth for access, erasure and the record of processing.
* Neutral, because third-party models need a second way to declare the same thing.
* Bad, because the check cannot tell whether a classification is correct. A field listed in `not_personal` by mistake passes.
* Bad, because personal data inside `JSONField` or free text is declared as one whole field.

### Confirmation

Tests cover each check, abstract base classes and multi-table inheritance. Projects can call `django_lgpd.testing.assert_all_fields_classified()` in their own test suite.

## Pros and Cons of the Options

### A dictionary in `settings.py`

* Good, because it also works for third-party models.
* Bad, because the model and its classification change in different files, and the reviewer sees only one.

### Custom field classes

* Good, because the classification cannot be separated from the field.
* Bad, because adopting or removing the package creates migrations in every model.

### A generated YAML file checked in CI

* Good, because it does not touch the models.
* Bad, because it has no effect at runtime, so access and erasure would need another declaration.

## Legal basis

The law defines what has to be classified. It does not decide where software declares it.

* Art. 5, I: "dado pessoal: informação relacionada a pessoa natural identificada ou identificável;"
* Art. 5, II: "dado pessoal sensível: dado pessoal sobre origem racial ou étnica, convicção religiosa, opinião política, filiação a sindicato ou a organização de caráter religioso, filosófico ou político, dado referente à saúde ou à vida sexual, dado genético ou biométrico, quando vinculado a uma pessoa natural;"
* Art. 11, § 1: "Aplica-se o disposto neste artigo a qualquer tratamento de dados pessoais que revele dados pessoais sensíveis e que possa causar dano ao titular, ressalvado o disposto em legislação específica."
* Art. 19, § 1: "Os dados pessoais serão armazenados em formato que favoreça o exercício do direito de acesso."
* Art. 37: "O controlador e o operador devem manter registro das operações de tratamento de dados pessoais que realizarem, especialmente quando baseado no legítimo interesse."

Source: [Lei 13.709/2018, compiled text, Planalto](https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2018/lei/l13709compilado.htm), read on 2026-12-17.

## Open questions

1. Art. 11, § 1 extends the rules for sensitive data to data that *reveals* sensitive data, for example the name of a special education programme. The package cannot detect this. Is it enough for the documentation to tell developers to wrap such fields in `Sensitive(...)`?
2. The data of children has no marker in this design. Art. 14 gives it specific rules. Should `PersonalData` have an attribute for models that hold data of children?
