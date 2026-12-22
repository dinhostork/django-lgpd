---
status: accepted
date: 2026-12-21
decision-makers: dinhostork
---

# Deadlines of data subject requests

## Context and Problem Statement

A data subject may ask for access to their data, erasure and other rights. The law sets a deadline for the full statement of access. For the other rights it refers to a regulation that the ANPD has not issued. How does the package give every request a due date without presenting a number of its own as if the law had set it?

## Decision Drivers

* A request without a due date is easily forgotten.
* A deadline must say where it comes from, so that nobody mistakes a policy for a legal duty.
* The deadline counts from the request of the data subject, which may arrive by email or letter days before someone registers it.
* A change in the settings must not move the deadline of a request already made.

## Considered Options

* The deadline of the law where there is one, and a setting for the rest, with the source stored in each request
* 15 days for every request
* A due date only for the requests that have one in the law

## Decision Outcome

We chose "The deadline of the law where there is one, and a setting for the rest, with the source stored in each request", because every request gets a due date and the reader can tell which ones the law sets.

| Kind | Deadline | `deadline_source` |
|---|---|---|
| `access` | 15 days | `art. 19, II` |
| `access`, with `SMALL_AGENT` | 30 days | `art. 19, II; Res. CD/ANPD 2/2022, art. 14, III` |
| `erasure` | `LGPD["REQUEST_DEADLINE_DAYS"]`, 15 by default | `project policy` |

* `REQUEST_DEADLINE_DAYS` applies to every kind without a deadline in the law, including the kinds of later versions. It never changes the deadline of `access`. `SMALL_AGENT` does not double it, because the project already chooses the number.
* `due_at` and `deadline_source` are computed when the request is opened and stored.
* The deadline counts from `received_at`, which is the current time unless the caller passes an earlier one. A time in the future raises `ValueError`. `created_at` keeps when the request was registered.
* Days are calendar days, counted from the exact time of the request. They are not extended when the last day is a holiday.
* `requested_by` is free text with the legal representative, who may have no account in the project. The project checks that they may represent the person.
* `refuse()` requires a reason, stores it and closes the request. Sending the answer is up to the project. Refusing a request that is no longer open raises `RequestClosedError`.
* The data subject is stored by primary key, as text, without a database constraint, for the reasons in ADR 0003.
* `fulfil()` closes an access request and returns the statement (ADR 0009).
* Opening and refusing write `request.opened` and `request.refused` to the audit trail in the same transaction (ADR 0007). The events hold neither the reason nor the representative, which may be personal data.

### Consequences

* Good, because `subject_requests.overdue()` covers every kind of request.
* Good, because the source stays with the request, even if the settings or the rules change later.
* Neutral, because if the ANPD regulates art. 18, § 5, the new deadlines come in a new version and apply to requests opened after it.
* Bad, because `requested_by` and `refusal_reason` may hold personal data, and an erasure does not remove them. See the open questions.
* Bad, because, unlike consent records, a request can be changed through the ORM. Its audit events cannot.

### Confirmation

Tests cover the deadline and source of each row of the table, the settings, `received_at`, the reason for a refusal, a second refusal, the overdue requests, and a request rolled back when its event fails.

## Pros and Cons of the Options

### 15 days for every request

* Good, because it is simple, and stricter than the law where the law is silent.
* Bad, because it presents 15 days as a legal deadline for rights that have none.

### A due date only for the requests that have one in the law

* Good, because it adds nothing to the law.
* Bad, because an erasure request could wait forever without appearing as overdue.

## Legal basis

* Art. 18, § 3: "Os direitos previstos neste artigo serão exercidos mediante requerimento expresso do titular ou de representante legalmente constituído, a agente de tratamento."
* Art. 18, § 4: "Em caso de impossibilidade de adoção imediata da providência de que trata o § 3º deste artigo, o controlador enviará ao titular resposta em que poderá:"
  * I: "comunicar que não é agente de tratamento dos dados e indicar, sempre que possível, o agente; ou"
  * II: "indicar as razões de fato ou de direito que impedem a adoção imediata da providência."
* Art. 18, § 5: "O requerimento referido no § 3º deste artigo será atendido sem custos para o titular, nos prazos e nos termos previstos em regulamento."
* Art. 19, caput: "A confirmação de existência ou o acesso a dados pessoais serão providenciados, mediante requisição do titular:"
  * I: "em formato simplificado, imediatamente; ou"
  * II: "por meio de declaração clara e completa, que indique a origem dos dados, a inexistência de registro, os critérios utilizados e a finalidade do tratamento, observados os segredos comercial e industrial, fornecida no prazo de até 15 (quinze) dias, contado da data do requerimento do titular."
* Resolução CD/ANPD nº 2/2022, Annex I, art. 14, caput: "Aos agentes de tratamento de pequeno porte será concedido prazo em dobro:"
  * I: "no atendimento das solicitações dos titulares referentes ao tratamento de seus dados pessoais, conforme previsto no art. 18, §§ 3º e 5º da LGPD, nos termos de regulamentação específica;"
  * III: "no fornecimento de declaração clara e completa, prevista no art. 19, II da LGPD;"
* Resolução CD/ANPD nº 2/2022, Annex I, art. 15: "Os agentes de tratamento de pequeno porte podem fornecer a declaração simplificada de que trata o art. 19, I, da LGPD no prazo de até quinze dias, contados da data do requerimento do titular."

The law sets no deadline for erasure. On 2026-12-21, the list of regulations of the ANPD has none that sets the deadlines of art. 18, § 5. The LGPD does not say how to count the days. The simplified answer of art. 19, I is immediate and does not need a request (#11), so art. 15 of the resolution is not used here.

Sources: [Lei 13.709/2018, compiled text, Planalto](https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2018/lei/l13709compilado.htm), [Resolução CD/ANPD nº 2/2022, ANPD](https://www.gov.br/anpd/pt-br/acesso-a-informacao/institucional/atos-normativos/regulamentacoes_anpd/resolucao-cd-anpd-no-2-de-27-de-janeiro-de-2022), and [regulations of the ANPD](https://www.gov.br/anpd/pt-br/acesso-a-informacao/institucional/atos-normativos/regulamentacoes_anpd), read on 2026-12-21.

## Open questions

The defaults above are technical, not legal advice. A lawyer should review these points before 1.0.

1. *How are the days counted?* The LGPD says "contado da data do requerimento do titular" and nothing else. The package counts from the exact time, so the due date is never later than the end of the 15th day. Whether a deadline that ends on a holiday moves to the next working day is open.
2. *How long may the controller keep the name of the representative and the reason for a refusal?* They show how the request was handled, but the representative is a third person with rights over their own data. The package keeps them and does not erase them.
3. *Is 15 days a reasonable default for erasure?* It repeats the deadline of art. 19, II, by analogy only. The law does not say so.
