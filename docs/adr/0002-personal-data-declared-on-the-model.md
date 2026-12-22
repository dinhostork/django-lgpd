---
status: accepted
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

`LGPD["SUBJECT_MODEL"]` names the model of the data subject. The default is `AUTH_USER_MODEL`. In that model, `subject` is `"self"`.

**Rules of the declaration**

* The `subject` path follows only `ForeignKey` and `OneToOneField`, so each row leads to one person. A relation to many rows, such as two students who share an `Address`, is refused: erasing the data of one person would erase the data of the other. Accepting it later would not break any project, but refusing it later would.
* A model adds its declaration to those of its abstract bases. If both name a field, the model decides. With plain Python inheritance, the fields of the base would be lost in silence.
* With multi-table inheritance, each model lists only the fields of its own table, so that no value is exported or erased twice.
* The rows of a person are read without the managers of the model, because a manager may hide rows that still hold personal data.
* `origin` says where the data comes from, for the answer to an access request. It is optional, and `lgpd.W004` warns when it is missing (ADR 0009).
* A malformed declaration, an unknown attribute or a second declaration of the same model stops Django from starting. The names of the fields are left to the checks below.

System checks validate the declaration:

| Check | Meaning |
|---|---|
| `lgpd.E001` | A concrete field of a declared model is in neither `fields` nor `not_personal` |
| `lgpd.E002` | A declared name does not exist, is in both lists, or has no column in the table of the model |
| `lgpd.E003` | The `subject` path does not lead to `SUBJECT_MODEL` |
| `lgpd.W001` | `SUBJECT_MODEL`, or a model with a relation to it or to a declared model, has no declaration |

Relation fields and generated primary keys (`AutoField` and `UUIDField`) do not need to be classified. Any other primary key does, because it may be personal, such as a CPF. `W001` is a warning because only the project can tell whether the related rows hold personal data. It follows only `ForeignKey` and `OneToOneField`, the relations that a `subject` path accepts. A model with no personal field is declared with all its fields in `not_personal`.

An error stops `runserver`, `migrate`, `makemigrations` and `test` too, as any Django check does. It does not stop a WSGI or ASGI server.

### Consequences

* Good, because `manage.py check` fails in CI when a field is added without classification.
* Good, because there is one source of truth for access, erasure and the record of processing.
* Neutral, because third-party models need a second way to declare the same thing.
* Bad, because the check cannot tell whether a classification is correct. A field listed in `not_personal` by mistake passes.
* Bad, because a relation can reveal personal data, even sensitive, and no check warns about it. A `ForeignKey` to `Religion` can be declared as a field, but a `ManyToManyField` has no column to declare.
* Bad, because a row shared by several people cannot be declared.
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
* Art. 5, V: "titular: pessoa natural a quem se referem os dados pessoais que são objeto de tratamento;"
* Art. 11, § 1: "Aplica-se o disposto neste artigo a qualquer tratamento de dados pessoais que revele dados pessoais sensíveis e que possa causar dano ao titular, ressalvado o disposto em legislação específica."
* Art. 14, caput: "O tratamento de dados pessoais de crianças e de adolescentes deverá ser realizado em seu melhor interesse, nos termos deste artigo e da legislação pertinente."
* Art. 14, § 1: "O tratamento de dados pessoais de crianças deverá ser realizado com o consentimento específico e em destaque dado por pelo menos um dos pais ou pelo responsável legal."
* Art. 19, § 1: "Os dados pessoais serão armazenados em formato que favoreça o exercício do direito de acesso."
* Art. 37: "O controlador e o operador devem manter registro das operações de tratamento de dados pessoais que realizarem, especialmente quando baseado no legítimo interesse."

Source: [Lei 13.709/2018, compiled text, Planalto](https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2018/lei/l13709compilado.htm), read on 2026-12-17.

## Answered questions

The law does not settle these points. The maintainer chose the defaults below on 2026-12-17. They are technical defaults, not legal advice, and should be reviewed by a lawyer before 1.0.

1. *Art. 11, § 1 extends the rules for sensitive data to data that reveals sensitive data, for example the name of a special education programme. The package cannot detect this. Is documentation enough?* Yes. The documentation tells developers to wrap such fields in `Sensitive(...)`. No check warns about them.
2. *Art. 14 gives specific rules to the data of children. Should `PersonalData` have an attribute for models that hold it?* Not in 0.1. The marker is left for 0.2, together with consent given by a parent or legal guardian. Until then, the package does not tell the data of children apart.
3. *Art. 5, V defines the data subject, but the law does not say what to do with a row that refers to several people, such as a shared address. Should the package accept it?* Not in 0.1. Each row has to lead to one person. A lawyer should review what access and erasure mean for shared rows.
