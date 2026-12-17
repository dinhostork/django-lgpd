---
status: accepted
date: 2026-12-17
decision-makers: dinhostork
---

# Two-phase erasure with retention rules

## Context and Problem Statement

Erasing a person's data touches many tables and cannot be undone. Part of the data may have to stay, for example because of a tax obligation. How do we erase what must go, keep what must stay, and show the operator both lists before anything changes?

## Decision Drivers

* The right to elimination in art. 18, VI covers data processed with consent and has the exceptions of art. 16. It does not cover everything stored about a person.
* The operator must be able to review the effect first.
* A failure halfway must leave nothing half erased.
* No related table may be missed in silence.

## Considered Options

* Two phases: a plan (`dry_run=True`), then execution in one transaction
* Immediate erasure in one step
* Soft delete, with a later purge

## Decision Outcome

We chose "Two phases: a plan, then execution in one transaction", because the operator sees what will be erased and what will be retained, with the reason for each, before the irreversible step.

**Phase 1, plan.** `erase(user, dry_run=True)` writes nothing to the subject's data and returns a report:

* `report.affected`: the number of rows per model;
* `report.retained`: the fields that stay, each with its reason;
* `report.uncovered`: related models that have no `PersonalData` declaration.

**Phase 2, execution.** `erase(user)` opens a transaction, locks the rows with `select_for_update()`, computes the plan again under the lock, overwrites the fields and writes the audit event. The `subject_erased` signal is sent after the commit, so that files and external systems are only touched when the erasure is final.

**What is retained.** A field stays when at least one of these is true:

1. A retention rule covers it. Each rule names one of the four items of art. 16 and a period.
2. A purpose with a legal basis other than consent still uses it. Its processing has not ended, and art. 18, VI does not reach it.

**How rows are found.** The `subject` paths declared on the models (ADR 0002) define the scope. Django's deletion `Collector` is not used for this, because it answers a different question: what a *delete* would cascade to. In a test with Django 5.2.20 and 6.1.4, the `Collector`:

* did not report rows related through `DO_NOTHING` or, in 6.1, `DB_CASCADE`;
* raised `ProtectedError` when a `PROTECT` relation had rows;
* reported `SET_NULL` relations only as updates of the foreign key, although such rows may hold personal data.

**What erasing means.** By default, the field is overwritten by its anonymiser and the row stays, so that foreign keys and totals keep working. Version 0.2 adds `on_erase = "delete"` per model, and that mode uses the `Collector`.

**Anonymised or pseudonymised.** The package calls a value anonymised only if the replacement does not derive from the original. Keyed hashes are offered separately, as pseudonymisers, and the result is still reported as personal data. The documentation must not promise that a row is anonymous: the remaining fields, combined, may still identify someone.

### Consequences

* Good, because the plan can be attached to the answer given to the data subject.
* Good, because computing the plan again under the lock covers changes made between the two phases.
* Neutral, because the result may differ from the plan the operator saw. The audit event stores the final one.
* Bad, because `select_for_update()` has no effect on SQLite. There, only the transaction protects the operation.
* Bad, because backups still contain the original data. Version 0.4 adds a command that repeats erasures after a restore.

### Confirmation

Tests cover a chain of related models, a failure in the middle that rolls everything back, a second run that changes nothing, retention of each kind, a concurrent change on PostgreSQL, and a fixed number of queries.

## Pros and Cons of the Options

### Immediate erasure in one step

* Good, because it is simpler.
* Bad, because the first time someone sees that a table was missing from the declaration is after the data is gone, or after it was left behind.

### Soft delete, with a later purge

* Good, because mistakes can be undone.
* Bad, because until the purge the data is still stored, and storing is processing (art. 5, X).

## Legal basis

* Art. 18, IV: "anonimização, bloqueio ou eliminação de dados desnecessários, excessivos ou tratados em desconformidade com o disposto nesta Lei;"
* Art. 18, VI: "eliminação dos dados pessoais tratados com o consentimento do titular, exceto nas hipóteses previstas no art. 16 desta Lei;"
* Art. 16: "Os dados pessoais serão eliminados após o término de seu tratamento, no âmbito e nos limites técnicos das atividades, autorizada a conservação para as seguintes finalidades:"
  * I: "cumprimento de obrigação legal ou regulatória pelo controlador;"
  * II: "estudo por órgão de pesquisa, garantida, sempre que possível, a anonimização dos dados pessoais;"
  * III: "transferência a terceiro, desde que respeitados os requisitos de tratamento de dados dispostos nesta Lei; ou"
  * IV: "uso exclusivo do controlador, vedado seu acesso por terceiro, e desde que anonimizados os dados."
* Art. 7, VI: "para o exercício regular de direitos em processo judicial, administrativo ou arbitral, esse último nos termos da Lei nº 9.307, de 23 de setembro de 1996 (Lei de Arbitragem);"
* Art. 11, II, d: "exercício regular de direitos, inclusive em contrato e em processo judicial, administrativo e arbitral, este último nos termos da Lei nº 9.307, de 23 de setembro de 1996 (Lei de Arbitragem);"
* Art. 5, XIV: "eliminação: exclusão de dado ou de conjunto de dados armazenados em banco de dados, independentemente do procedimento empregado;"
* Art. 12, caput: "Os dados anonimizados não serão considerados dados pessoais para os fins desta Lei, salvo quando o processo de anonimização ao qual foram submetidos for revertido, utilizando exclusivamente meios próprios, ou quando, com esforços razoáveis, puder ser revertido."
* Art. 13, § 4: "Para os efeitos deste artigo, a pseudonimização é o tratamento por meio do qual um dado perde a possibilidade de associação, direta ou indireta, a um indivíduo, senão pelo uso de informação adicional mantida separadamente pelo controlador em ambiente controlado e seguro."
* Art. 18, § 6: "O responsável deverá informar, de maneira imediata, aos agentes de tratamento com os quais tenha realizado uso compartilhado de dados a correção, a eliminação, a anonimização ou o bloqueio dos dados, para que repitam idêntico procedimento, exceto nos casos em que esta comunicação seja comprovadamente impossível ou implique esforço desproporcional."

The law does not require a preview, a transaction or a specific way of erasing. Art. 13, § 4 defines pseudonymisation only "para os efeitos deste artigo", which deals with public health research. This project borrows the definition.

Source: [Lei 13.709/2018, compiled text, Planalto](https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2018/lei/l13709compilado.htm), read on 2026-12-17.

## Answered questions

The law does not settle points 1, 2 and 4. The maintainer chose the defaults below on 2026-12-17. They are technical defaults, not legal advice, and should be reviewed by a lawyer before 1.0.

1. *Does overwriting a value count as "eliminação"?* The package overwrites by default, and 0.2 adds row deletion per model. Art. 5, XIV accepts any procedure, but art. 18, IV lists "anonimização" and "eliminação" as different things.
2. *Is it right to retain a field because another purpose with a different legal basis still uses it?* Yes, following the wording of art. 18, VI. An erasure request may therefore change very little in some systems, and the answer to the data subject has to explain why.
3. *Should `anon.CPF()` produce a valid CPF?* Not by default. A random CPF with correct check digits may belong to a real person, so the row would point to someone else. The default produces wrong check digits, which no real CPF has. `anon.CPF(valid=True)` is an option.
4. *Art. 16 does not mention the defence of rights in legal proceedings, which is a legal basis in art. 7, VI. Should the package accept a retention rule for that reason?* Not for now. A retention rule has to name one of the four items of art. 16. A lawyer reviews this point before 1.0. The review should also cover item 2 of "What is retained": a purpose based on art. 7, VI, or on art. 11, II, d for sensitive data, keeps a field while it uses it, even without a retention rule.
