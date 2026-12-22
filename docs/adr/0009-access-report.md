---
status: accepted
date: 2026-12-21
decision-makers: dinhostork
---

# Access report built on demand and not stored

## Context and Problem Statement

A data subject may ask whether the controller has their data, and receive it. The law gives two forms: a simplified one, at once, and a full statement with the origin of the data, the criteria and the purpose of the processing. The package knows the data, the purposes and the legal bases, but not the origin or the criteria. Where does a project declare them, what goes into the report, and does the package keep it?

## Decision Drivers

* The statement must be complete, and a gap must be visible to whoever delivers it.
* A stored report is a second copy of all the data of a person, which an erasure would have to reach.
* A request must not appear as fulfilled when its delivery failed.
* The deadline runs even when a declaration is incomplete.

## Considered Options

* Build the report when the request is fulfilled, return it and do not store it
* Store the report with the request

## Decision Outcome

We chose "Build the report when the request is fulfilled, return it and do not store it", because storing it would copy all the data of a person into a table of the package.

**Declarations**

```python
class PersonalData:
    subject = "user"
    origin = "Informed by the student at enrollment."
    fields = {...}


purposes.register(..., criteria="Kept while the student is enrolled.")
```

* `origin` belongs to the model and `criteria` to the purpose. Both are free text and stay in the code, as the consent texts do (ADR 0003). A model inherits the origin of its bases, unless it sets its own.
* Both are optional. `lgpd.W004` warns about a declaration with personal fields and no origin, and `lgpd.W005` about a purpose without criteria.

**The simplified form**

`subject_requests.summary(person)` returns the kinds of data that exist: the models and the names of their fields, without values. It is empty when there is none. It opens no request and writes no audit event, because it reveals no value.

**The full statement**

`SubjectRequest.fulfil()` returns an `AccessReport` and closes the request.

| Attribute | Content |
|---|---|
| `data` | For each model with rows of the person: the origin, the names of the fields, which are sensitive, and the values |
| `purposes` | The registered purposes that use this data, with their legal bases and criteria |
| `consents`, `requests` | What the package itself holds: consent records, with IP address and user agent, and requests |
| `has_records` | `False` when there is neither data nor a consent record |
| `missing` | Each origin, criteria or purpose that the project did not declare |

* A gap does not stop the request from being fulfilled. The report lists it in `missing`, for the controller to complete before delivery.
* A field of a file holds its path, not its content, and a relation holds its key.
* The request, the report and the `request.fulfilled` event share one transaction. The event has the names of the fields and the number of rows of each model, never the values (ADR 0007). If the caller delivers the report in an outer transaction, a failed delivery leaves the request open.
* The report also works after the row of the person was deleted, and then says that there is no record.
* An erasure request raises `NotImplementedError` until #16.

### Consequences

* Good, because the package keeps no copy of the data, so there is nothing more to erase or protect.
* Good, because each model takes one query, whatever the number of rows.
* Neutral, because the project turns the report into a file or a page. JSON comes in 0.2 (#22) and a printable page in 0.3 (#37).
* Bad, because the package cannot show later what was delivered, only which fields and how many rows. A project that needs the report again has to open another request. Downloading the report of a fulfilled request (#24) will have to build it again or store it.
* Bad, because the package cannot tell whether the text of an origin or of the criteria is good enough.
* Bad, because every declared field is in the report, including one that should not leave the system, such as the hash of a password declared as personal. The project must remove it before delivery.
* Bad, because all the rows of a person are in memory at once (#48).
* Bad, because only a person with a row in `SUBJECT_MODEL` can open a request. Someone who was never registered and asks whether there is data about them is not covered.

### Confirmation

Tests cover each attribute, data of another person, hidden rows, inherited fields, a deleted person, the number of queries with 10 and 1,000 rows, a failed event and a failed delivery.

## Pros and Cons of the Options

### Store the report with the request

* Good, because the controller can show exactly what was delivered, and the data subject can download it later.
* Bad, because it keeps every value of a person, sensitive data included, beyond the purpose for which it was collected.
* Bad, because erasure and retention rules would have to cover the reports too.

## Legal basis

* Art. 6, III: "necessidade: limitação do tratamento ao mínimo necessário para a realização de suas finalidades, com abrangência dos dados pertinentes, proporcionais e não excessivos em relação às finalidades do tratamento de dados;"
* Art. 6, IV: "livre acesso: garantia, aos titulares, de consulta facilitada e gratuita sobre a forma e a duração do tratamento, bem como sobre a integralidade de seus dados pessoais;"
* Art. 18, caput: "O titular dos dados pessoais tem direito a obter do controlador, em relação aos dados do titular por ele tratados, a qualquer momento e mediante requisição:"
  * I: "confirmação da existência de tratamento;"
  * II: "acesso aos dados;"
* Art. 19, caput: "A confirmação de existência ou o acesso a dados pessoais serão providenciados, mediante requisição do titular:"
  * I: "em formato simplificado, imediatamente; ou"
  * II: "por meio de declaração clara e completa, que indique a origem dos dados, a inexistência de registro, os critérios utilizados e a finalidade do tratamento, observados os segredos comercial e industrial, fornecida no prazo de até 15 (quinze) dias, contado da data do requerimento do titular."

The law does not define "origem" or "critérios", does not say what the simplified format holds, and does not say whether the controller keeps a copy of the statement. Trade and industrial secrets are up to the project, which writes the criteria.

Source: [Lei 13.709/2018, compiled text, Planalto](https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2018/lei/l13709compilado.htm), read on 2026-12-21.

## Open questions

The defaults above are technical, not legal advice. A lawyer should review these points before 1.0.

1. *Is the audit trail part of the data that the statement must include?* The package leaves it out. It holds the key of the person and what was done, not the values of their data.
2. *Is a list of the kinds of data enough for the simplified format of art. 19, I?* The package reads it as confirmation that processing exists. The values come with the full statement.
3. *Must the controller keep a copy of what it delivered?* The package keeps only the audit event.
