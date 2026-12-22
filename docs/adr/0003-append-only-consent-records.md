---
status: accepted
date: 2026-12-17
decision-makers: dinhostork
---

# Append-only consent records

## Context and Problem Statement

The controller has to prove that consent was obtained according to the law, and the data subject can revoke it at any time. How do we store consent so that granting, revoking and granting again all remain provable?

## Decision Drivers

* The proof covers the past: what was agreed to, when, and under which text.
* Revocation must not destroy the proof that earlier processing was covered.
* IP address and user agent are personal data too, so collecting them needs a reason.

## Considered Options

* Append-only records, where the latest one gives the current state
* One row per subject and purpose, with `granted_at` and `revoked_at`
* A mutable row plus a generic history package

## Decision Outcome

We chose "Append-only records, where the latest one gives the current state", because the history is the data itself and not a side effect that can be switched off.

* `consent.grant()` and `consent.revoke()` each insert a `ConsentRecord`. No API updates or deletes one.
* Each record stores the action, the purpose key, the subject identifier, the time, the `text_version` and the SHA-256 of the text shown. `granted_by`, for consent given by a parent or guardian, comes in 0.2 with the relationship and how it was verified (#20).
* Texts are registered with the purpose, as `purposes.register(..., texts={version: text})`, and only for a purpose whose `basis` or `sensitive_basis` is consent. `grant()` with an unregistered version raises `LookupError`, and `grant()` for a purpose not based on consent raises `ValueError`. The project must keep the old texts, because the digest proves nothing without them.
* IP address and user agent are stored only when the caller passes `request`. The IP address is `REMOTE_ADDR`, because `X-Forwarded-For` can be forged by the client. Behind a proxy, the project sets `REMOTE_ADDR` from the header its own proxy writes. An invalid address is stored as empty.
* `revoke()` always writes a record, even without an active consent, because a revocation is evidence and the consent may have been given before the package was installed. It accepts a purpose that has left the code, as long as the `Purpose` table has it, so that revocation stays possible at any time. `grant()` and `has()` accept only purposes registered in the code.
* Each grant and revocation writes an `AuditEvent` in the same transaction (ADR 0007), without the IP address or user agent. `consent_granted` and `consent_revoked` are sent after the commit, with `record` and `subject`.
* The subject is stored as an identifier without a database constraint. With a cascading foreign key, deleting the user would delete the proof. With `PROTECT`, it would block deletions in the host project.
* `save()` on an existing record, `delete()`, and the queryset methods `update()`, `delete()` and `bulk_update()` raise `AppendOnlyError`. Overriding only the model is not enough: `QuerySet.delete()` does not call `Model.delete()`.
* A new text version does not invalidate earlier consent. Art. 8, § 6 requires the controller to inform the subject, who may then revoke. It does not say that consent lapses.

### Consequences

* Good, because the state at any past date can be computed.
* Good, because a revocation is evidence as strong as a grant.
* Neutral, because reading the current state means finding the latest row, which needs an index on subject, purpose and time.
* Bad, because raw SQL can still change a row. Version 0.2 detects this with the hash chain of the audit trail, and 1.0 adds database triggers.
* Bad, because records with an IP address survive an erasure request. See the answered questions.

### Confirmation

Tests assert that every write path on an existing record raises an error, that grant, revoke and grant produce three rows, that the signals wait for the commit, and that the record and its audit event are rolled back together.

## Pros and Cons of the Options

### One row per subject and purpose

* Good, because the current state is a simple lookup.
* Bad, because granting again overwrites the previous period.

### A mutable row plus a generic history package

* Good, because it needs little code.
* Bad, because it adds a dependency, and bulk operations may skip the history.

## Legal basis

* Art. 8, caput: "O consentimento previsto no inciso I do art. 7º desta Lei deverá ser fornecido por escrito ou por outro meio que demonstre a manifestação de vontade do titular."
* Art. 8, § 2: "Cabe ao controlador o ônus da prova de que o consentimento foi obtido em conformidade com o disposto nesta Lei."
* Art. 8, § 4: "O consentimento deverá referir-se a finalidades determinadas, e as autorizações genéricas para o tratamento de dados pessoais serão nulas."
* Art. 8, § 5: "O consentimento pode ser revogado a qualquer momento mediante manifestação expressa do titular, por procedimento gratuito e facilitado, ratificados os tratamentos realizados sob amparo do consentimento anteriormente manifestado enquanto não houver requerimento de eliminação, nos termos do inciso VI do caput do art. 18 desta Lei."
* Art. 8, § 6: "Em caso de alteração de informação referida nos incisos I, II, III ou V do art. 9º desta Lei, o controlador deverá informar ao titular, com destaque de forma específica do teor das alterações, podendo o titular, nos casos em que o seu consentimento é exigido, revogá-lo caso discorde da alteração."
* Art. 18, IX: "revogação do consentimento, nos termos do § 5º do art. 8º desta Lei."
* Art. 14, § 1: "O tratamento de dados pessoais de crianças deverá ser realizado com o consentimento específico e em destaque dado por pelo menos um dos pais ou pelo responsável legal."
* Art. 14, § 5: "O controlador deve realizar todos os esforços razoáveis para verificar que o consentimento a que se refere o § 1º deste artigo foi dado pelo responsável pela criança, consideradas as tecnologias disponíveis."
* Art. 6, III: "necessidade: limitação do tratamento ao mínimo necessário para a realização de suas finalidades, com abrangência dos dados pertinentes, proporcionais e não excessivos em relação às finalidades do tratamento de dados;"

The law requires proof. It does not say which fields make up the proof, does not mention IP address or user agent, and does not require the record to be immutable. Those are choices of this project.

Source: [Lei 13.709/2018, compiled text, Planalto](https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2018/lei/l13709compilado.htm), read on 2026-12-17 and again on 2026-12-21.

## Answered questions

The law does not settle these points. The maintainer chose the defaults below on 2026-12-17. They are technical defaults, not legal advice, and should be reviewed by a lawyer before 1.0.

1. *After an erasure request, may the controller keep the consent record, including IP address and user agent?* The record is kept and listed in `report.retained`. The burden of proof in art. 8, § 2 supports this, but art. 16 does not list "proof of consent" among the purposes that allow retention.
2. *Does revocation alone require elimination?* Revocation does not erase anything. It emits `consent_revoked`, so that the project can act. Art. 8, § 5 mentions a separate elimination request, while art. 15, III treats revocation as the end of processing and art. 16 says that data is eliminated after it.
3. *Is storing IP address and user agent proportionate under art. 6, III?* They are stored only when the caller passes `request`.
4. *Should a revocation be recorded when there is no active consent?* Yes, decided on 2026-12-21. Art. 8, § 5 allows revocation at any time, and the request itself is evidence. The state stays "no consent".
5. *Can consent to a purpose that has left the code still be revoked?* Yes, decided on 2026-12-21, while the `Purpose` table has it. A purpose leaving the code does not prove that processing stopped everywhere.
