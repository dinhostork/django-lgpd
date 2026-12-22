---
status: accepted
date: 2026-12-17
decision-makers: dinhostork
---

# Purposes declared in code, mirrored in a table on migrate

## Context and Problem Statement

Every use of personal data needs a purpose and a legal basis. Consent records, access reports and erasure all need to name the purpose behind a field. Where should a project declare its purposes, and how do records refer to a purpose after it changes or is removed?

## Decision Drivers

* The code that uses a field and the purpose that justifies it should be reviewed together.
* A record, such as a consent record, must still name its purpose after the purpose leaves the code.
* A new personal field must not go unnoticed without a purpose, as a new field must not go unnoticed without a classification (ADR 0002).

## Considered Options

* Purposes registered in `lgpd.py`, mirrored in a table on `migrate`
* Purposes as rows that the DPO edits in the admin
* Purposes only in code, with no table

## Decision Outcome

We chose "Purposes registered in `lgpd.py`, mirrored in a table on `migrate`", because a change to a purpose goes through the same review as the code that depends on it, and the table keeps purposes that left the code.

```python
# school/lgpd.py, imported when Django starts, as admin.py is
from django_lgpd import LegalBasis, SensitiveBasis, purposes

purposes.register(
    "special-education",
    name="Special education support",
    basis=LegalBasis.LEGAL_OBLIGATION,
    sensitive_basis=SensitiveBasis.LEGAL_OBLIGATION,
    fields=["school.Student.disability"],
)
```

**Rules of the registration**

* The key identifies the purpose for good. Renaming it creates a new purpose and leaves the old one inactive.
* A purpose has one basis, a member of `LegalBasis`, which lists art. 7, I to X. A string or `None` is refused.
* A purpose that uses a sensitive field also needs `sensitive_basis`, a member of `SensitiveBasis`, which lists art. 11, I and II, "a" to "g". Art. 11 has no legitimate interest, no contract and no credit protection, so these bases cannot cover sensitive data. A `LegalBasis` or a string in `sensitive_basis` is refused.
* `fields` names at least one personal field, as `"app_label.Model.field"`. Art. 8, § 4 voids generic authorisations, so a purpose without fields is refused.
* A malformed registration, or a key registered twice, stops Django from starting. Whether each field exists and is personal is left to the checks below, because an `lgpd.py` may name a model declared in the `lgpd.py` of another app.
* `criteria` holds the criteria that the processing follows, for the answer to an access request. It is optional, is not in the table, and `lgpd.W005` warns when it is missing (ADR 0009).
* An inherited field counts for the model whose table has it, as in ADR 0002.

**The `Purpose` table**

* `migrate` creates a row for each new purpose, updates the rows that changed, and marks with `active=False` the purposes that are no longer registered. Rows are never deleted. A purpose that returns to the code is active again.
* The values of `LegalBasis` are stored in the table: `consent`, `legal_obligation`, `public_policy`, `research`, `contract`, `legal_claims`, `vital_interest`, `health_protection`, `legitimate_interest` and `credit_protection`. The values of `SensitiveBasis` are `consent`, `legal_obligation`, `public_policy`, `research`, `exercise_of_rights`, `vital_interest`, `health_protection` and `fraud_prevention`, with an empty string when there is none. A value has the same name in both lists when the item means the same. Art. 11, II, d is `exercise_of_rights` and not `legal_claims`, because it also covers contracts. Changing a value needs a data migration.
* Nothing happens on a database where a router refuses the table, or before the migration that creates it has run.
* The table holds the current state of each purpose. Each change writes an `AuditEvent` with the old and new values, in the same transaction (ADR 0007).

System checks validate the purposes:

| Check | Meaning |
|---|---|
| `lgpd.E004` | A purpose uses a sensitive field and has no `sensitive_basis` |
| `lgpd.E005` | A field of a purpose does not exist, is in a model without a declaration, or is not in the `fields` of the declaration |
| `lgpd.W003` | A personal field of a declaration is used by no purpose |

`W003` is a warning, because only the project knows whether a field is still needed. The hint suggests not keeping a field that no purpose needs.

### Consequences

* Good, because `manage.py check` fails in CI when a field of a purpose is misspelt, and warns when a personal field has no purpose.
* Good, because consent records and reports can refer to a purpose that has left the code.
* Neutral, because a DPO who does not edit code depends on a developer to change a purpose.
* Good, because the audit trail keeps the earlier values of each purpose from the first change after 0.1 is installed (ADR 0007). Earlier history is only in the repository.
* Bad, because the table only changes on `migrate`. A deploy that skips `migrate` leaves it out of date, while the code already uses the new purposes.
* Bad, because the package cannot tell whether the basis fits the processing. A purpose registered with the wrong basis passes every check.

### Confirmation

Tests cover each registration error, both lists of bases, discovery through `lgpd.py`, creation, update, deactivation and reactivation on `migrate`, the audit event of each, routers, and the three checks.

## Pros and Cons of the Options

### Purposes as rows that the DPO edits in the admin

* Good, because the DPO can change a purpose without a deploy.
* Bad, because a purpose edited in the admin is not reviewed with the code that relies on it, and the checks cannot see it in CI.

### Purposes only in code, with no table

* Good, because there is a single place to look.
* Bad, because a consent record could name a purpose that no longer exists anywhere.

## Legal basis

* Art. 6, I: "finalidade: realização do tratamento para propósitos legítimos, específicos, explícitos e informados ao titular, sem possibilidade de tratamento posterior de forma incompatível com essas finalidades;"
* Art. 7, caput: "O tratamento de dados pessoais somente poderá ser realizado nas seguintes hipóteses:"
  * I: "mediante o fornecimento de consentimento pelo titular;"
  * II: "para o cumprimento de obrigação legal ou regulatória pelo controlador;"
  * III: "pela administração pública, para o tratamento e uso compartilhado de dados necessários à execução de políticas públicas previstas em leis e regulamentos ou respaldadas em contratos, convênios ou instrumentos congêneres, observadas as disposições do Capítulo IV desta Lei;"
  * IV: "para a realização de estudos por órgão de pesquisa, garantida, sempre que possível, a anonimização dos dados pessoais;"
  * V: "quando necessário para a execução de contrato ou de procedimentos preliminares relacionados a contrato do qual seja parte o titular, a pedido do titular dos dados;"
  * VI: "para o exercício regular de direitos em processo judicial, administrativo ou arbitral, esse último nos termos da Lei nº 9.307, de 23 de setembro de 1996 (Lei de Arbitragem);"
  * VII: "para a proteção da vida ou da incolumidade física do titular ou de terceiro;"
  * VIII: "para a tutela da saúde, exclusivamente, em procedimento realizado por profissionais de saúde, serviços de saúde ou autoridade sanitária;"
  * IX: "quando necessário para atender aos interesses legítimos do controlador ou de terceiro, exceto no caso de prevalecerem direitos e liberdades fundamentais do titular que exijam a proteção dos dados pessoais; ou"
  * X: "para a proteção do crédito, inclusive quanto ao disposto na legislação pertinente."
* Art. 11, caput: "O tratamento de dados pessoais sensíveis somente poderá ocorrer nas seguintes hipóteses:"
  * I: "quando o titular ou seu responsável legal consentir, de forma específica e destacada, para finalidades específicas;"
  * II: "sem fornecimento de consentimento do titular, nas hipóteses em que for indispensável para:"
    * a: "cumprimento de obrigação legal ou regulatória pelo controlador;"
    * b: "tratamento compartilhado de dados necessários à execução, pela administração pública, de políticas públicas previstas em leis ou regulamentos;"
    * c: "realização de estudos por órgão de pesquisa, garantida, sempre que possível, a anonimização dos dados pessoais sensíveis;"
    * d: "exercício regular de direitos, inclusive em contrato e em processo judicial, administrativo e arbitral, este último nos termos da Lei nº 9.307, de 23 de setembro de 1996 (Lei de Arbitragem);"
    * e: "proteção da vida ou da incolumidade física do titular ou de terceiro;"
    * f: "tutela da saúde, exclusivamente, em procedimento realizado por profissionais de saúde, serviços de saúde ou autoridade sanitária; ou"
    * g: "garantia da prevenção à fraude e à segurança do titular, nos processos de identificação e autenticação de cadastro em sistemas eletrônicos, resguardados os direitos mencionados no art. 9º desta Lei e exceto no caso de prevalecerem direitos e liberdades fundamentais do titular que exijam a proteção dos dados pessoais."
* Art. 7, § 4: "É dispensada a exigência do consentimento previsto no caput deste artigo para os dados tornados manifestamente públicos pelo titular, resguardados os direitos do titular e os princípios previstos nesta Lei."
* Art. 8, § 4: "O consentimento deverá referir-se a finalidades determinadas, e as autorizações genéricas para o tratamento de dados pessoais serão nulas."
* Art. 9, I: "finalidade específica do tratamento;"
* Art. 9, § 2: "Na hipótese em que o consentimento é requerido, se houver mudanças da finalidade para o tratamento de dados pessoais não compatíveis com o consentimento original, o controlador deverá informar previamente o titular sobre as mudanças de finalidade, podendo o titular revogar o consentimento, caso discorde das alterações."
* Art. 37: "O controlador e o operador devem manter registro das operações de tratamento de dados pessoais que realizarem, especialmente quando baseado no legítimo interesse."

The law requires a basis and a specific purpose for each processing. It does not say how software records them, and it does not say whether one purpose may rest on several bases.

Source: [Lei 13.709/2018, compiled text, Planalto](https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2018/lei/l13709compilado.htm), read on 2026-12-17.

## Answered questions

The law does not settle these points. The maintainer chose the defaults below on 2026-12-17. They are technical defaults, not legal advice, and should be reviewed by a lawyer before 1.0.

1. *Art. 7, § 4 waives consent for data made manifestly public by the data subject. Should it be a member of `LegalBasis`?* No. It is a paragraph that waives consent, not an item of the caput. A project that processes such data registers the purpose with one of the ten bases.
2. *May a purpose rest on more than one basis?* Not in the package. When two bases apply, the project registers two purposes, each with its own fields.
3. *Art. 9, § 2 requires informing the data subject before a purpose based on consent changes in a way that is not compatible with the original consent. What does the package do when such a purpose changes?* In 0.1, `migrate` updates the row and writes an `AuditEvent` with the old and new values (ADR 0007). Telling whether the change is compatible, and informing the data subject, is up to the project.
4. *Art. 11 says that sensitive data "somente poderá" be processed under its own items. Does a purpose that uses only sensitive fields still need a basis from art. 7?* The package requires `basis` on every purpose in 0.1, so that the registration stays the same for all purposes. For such a purpose, the project chooses the item of art. 7 that matches its item of art. 11. Making `basis` optional later would not break any project.
