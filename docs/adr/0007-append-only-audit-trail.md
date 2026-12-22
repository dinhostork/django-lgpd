---
status: accepted
date: 2026-12-21
decision-makers: dinhostork
---

# Append-only audit trail

## Context and Problem Statement

The controller has to show which measures it took to comply with the law. The package registers purposes, records consent and opens requests, and will erase data. Each of these actions should leave evidence of what was done, when and by whom. How do we record the actions of the package so that the evidence does not itself become a store of personal data, and so that it cannot be edited through the application?

## Decision Drivers

* Evidence of an action must exist exactly when the action happened: an action without its event, or an event without its action, is misleading.
* The trail should not copy the personal data it is about. An erasure that leaves the erased values in the trail would undo itself.
* An event, once written, should not change through the ORM. Raw SQL is a separate problem, covered by AUD-2 in 0.2.
* The trail must outlive the rows it refers to, including the user row after an erasure.

## Considered Options

* One append-only `AuditEvent` table, written by the package in the transaction of each action
* A generic history package, such as one that copies each row on save
* Log messages through the `logging` module

## Decision Outcome

We chose "One append-only `AuditEvent` table, written by the package in the transaction of each action", because the event and the action are committed or rolled back together, and the table stores names instead of values.

**What an event holds**

| Column | Content |
|---|---|
| `created_at` | When the action happened |
| `action` | What happened, such as `purpose.changed` |
| `actor` | Primary key of the user who acted, as text. Empty when no user is known, as in `migrate` or for an anonymous visitor |
| `subject` | Primary key of the data subject, as text. Empty when there is none, as for purposes |
| `model`, `object_id` | The object acted on, such as `lgpd_django.Purpose` and the key of the purpose |
| `fields` | Names of the personal fields whose data the action read or changed, as `app_label.Model.field` |
| `details` | Metadata of the action, such as the old and new values of a purpose. Never the value of a personal field |

* `actor` and `subject` have no foreign key. With a cascading key, deleting a user would delete the evidence. With `PROTECT`, it would block deletions in the host project. The same reasoning is in ADR 0003.
* `action` has no `choices` in the database. The values live in `django_lgpd.audit.Action`, so that later issues add actions without a migration. A stored value never changes.
* Only the package writes events in 0.1, through the internal `django_lgpd.audit.record()`. It refuses to write outside a transaction, so that an event cannot be committed apart from its action. Projects read the trail with `AuditEvent.objects`.

**Append only**

* `save()` on an existing event, `delete()`, and the queryset methods `update()`, `delete()` and `bulk_update()` raise `django_lgpd.exceptions.AppendOnlyError`. `update_or_create()` raises too, because it calls `save()`.
* `save()` always inserts. A new instance given the primary key of an existing event fails with `IntegrityError` instead of replacing it.
* `create()` and `bulk_create()` still work.

**Purposes**

`migrate` writes one event for each `Purpose` row it creates, changes, deactivates or reactivates (`purpose.created`, `purpose.changed`, `purpose.deactivated`, `purpose.reactivated`), in the transaction that changes the row. `details` holds the old and new name, legal bases, fields and `active`, with `old` empty for a new purpose. If the event cannot be written, the row is not changed. If a router keeps `AuditEvent` out of a database, the purposes are not synchronised there, so that no change goes unrecorded. A project that upgrades gets no event for the purposes it already has: the trail starts with the first change after the upgrade.

Each grant and revocation of consent writes `consent.granted` or `consent.revoked`, with the purpose and text version in `details` and the logged-in user, if any, as `actor` (ADR 0003). Opening and refusing a request write `request.opened` and `request.refused`, with the kind of the request in `details`, and the due date and its source when it is opened (ADR 0008). Fulfilling an access request writes `request.fulfilled`, with the names of the fields in `fields` and the number of rows of each model in `details` (ADR 0009). Erasure (#16) writes its events when that issue is done.

### Consequences

* Good, because a DPO can show what the package did, when, and at whose request, without the trail holding the data it is about.
* Good, because the earlier values of a purpose are now in the database, not only in the repository (ADR 0005).
* Neutral, because the events of a purpose are written by `migrate`, which runs with no user, so `actor` is empty for them.
* Bad, because raw SQL and database administrators can still change or delete events. Version 0.2 detects this with a hash chain (AUD-2), and 1.0 adds database triggers.
* Bad, because the trail grows without limit. The package has no way to delete old events. See the open questions.
* Bad, because the primary key of a data subject stays in the trail after an erasure. See the answered questions.

### Confirmation

Tests cover each write path that must fail, insertion with an existing key, an event rolled back with its action, `record()` outside a transaction, the columns of the table, each event written by `migrate`, a failure while writing an event, routers, and a database migrated only up to 0002.

## Pros and Cons of the Options

### A generic history package

* Good, because it needs little code.
* Bad, because it copies the whole row, values of personal data included.
* Bad, because it adds a dependency, and bulk operations may skip the history.

### Log messages through the `logging` module

* Good, because projects already collect logs.
* Bad, because a log is written apart from the transaction, so a rolled-back action may still be logged, and the package cannot tell whether the log is kept.

## Legal basis

* Art. 6, VII: "segurança: utilização de medidas técnicas e administrativas aptas a proteger os dados pessoais de acessos não autorizados e de situações acidentais ou ilícitas de destruição, perda, alteração, comunicação ou difusão;"
* Art. 6, X: "responsabilização e prestação de contas: demonstração, pelo agente, da adoção de medidas eficazes e capazes de comprovar a observância e o cumprimento das normas de proteção de dados pessoais e, inclusive, da eficácia dessas medidas."
* Art. 13, § 4: "Para os efeitos deste artigo, a pseudonimização é o tratamento por meio do qual um dado perde a possibilidade de associação, direta ou indireta, a um indivíduo, senão pelo uso de informação adicional mantida separadamente pelo controlador em ambiente controlado e seguro."
* Art. 37: "O controlador e o operador devem manter registro das operações de tratamento de dados pessoais que realizarem, especialmente quando baseado no legítimo interesse."
* Art. 40: "A autoridade nacional poderá dispor sobre padrões de interoperabilidade para fins de portabilidade, livre acesso aos dados e segurança, assim como sobre o tempo de guarda dos registros, tendo em vista especialmente a necessidade e a transparência."
* Art. 46, caput: "Os agentes de tratamento devem adotar medidas de segurança, técnicas e administrativas aptas a proteger os dados pessoais de acessos não autorizados e de situações acidentais ou ilícitas de destruição, perda, alteração, comunicação ou qualquer forma de tratamento inadequado ou ilícito."
* Art. 46, § 1: "A autoridade nacional poderá dispor sobre padrões técnicos mínimos para tornar aplicável o disposto no caput deste artigo, considerados a natureza das informações tratadas, as características específicas do tratamento e o estado atual da tecnologia, especialmente no caso de dados pessoais sensíveis, assim como os princípios previstos no caput do art. 6º desta Lei."

The law requires the controller to demonstrate compliance and to protect data against alteration. It does not require an audit trail, does not say what one holds, and leaves technical standards and the retention time of records to the ANPD. On 2026-12-21, no resolution of the ANPD listed on gov.br/anpd sets either. Art. 37 asks for a record of processing operations, which describes the processing as a whole. This trail can support that record but does not replace it.

Sources: [Lei 13.709/2018, compiled text, Planalto](https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2018/lei/l13709compilado.htm), and [regulations of the ANPD](https://www.gov.br/anpd/pt-br/acesso-a-informacao/institucional/atos-normativos/regulamentacoes_anpd), read on 2026-12-21.

## Answered questions

The law does not settle these points. The maintainer chose the defaults below on 2026-12-21. They are technical defaults, not legal advice, and should be reviewed by a lawyer before 1.0.

1. *May the trail keep the primary key of a data subject after an erasure?* Yes. The key alone does not identify the person once the row is anonymised, which is close to pseudonymisation as art. 13, § 4 describes it, and without it the trail could not show that the request was answered. A lawyer should confirm that this is not personal data that art. 16 requires to be eliminated.
2. *Should projects write their own events?* Not in 0.1. `record()` is internal, so the package controls what goes into `details`. Making it public later does not break any project.

## Open questions

1. *How long should events be kept?* Art. 40 leaves the retention time of records to the ANPD, which has not set it. The package keeps events forever and offers no way to delete them. A project that needs to delete old events can only use raw SQL, which the hash chain of 0.2 will have to account for.
