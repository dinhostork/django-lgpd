---
status: accepted
date: 2026-12-17
decision-makers: dinhostork
---

# Small agents opt in

## Context and Problem Statement

Res. CD/ANPD 2/2022 gives small agents, such as micro and small companies and startups, doubled deadlines for requests from data subjects and other simpler duties. A small agent loses this treatment when its revenue is above a limit, when it belongs to a larger group, or when it carries out high-risk processing. The package cannot see revenue or groups, and can only see part of what makes processing high risk. How does a project say that it is a small agent, and how does the package keep it from relying on deadlines it may not have?

## Decision Drivers

* A deadline longer than the one the law allows is worse than a shorter one: missing it is a breach.
* High-risk processing depends on scale and on the effect on the data subjects, which code cannot measure.
* Sensitive data is one of the specific criteria of high risk, and the package knows which fields are sensitive.

## Considered Options

* A setting, off by default, with a warning when sensitive fields are declared
* A setting, on by default
* A setting that the package turns off when sensitive fields are declared
* No support for small agents

## Decision Outcome

We chose "A setting, off by default, with a warning when sensitive fields are declared", because the default never gives a deadline longer than the law allows, and the warning appears when the setting is turned on.

```python
LGPD = {"SMALL_AGENT": True}
```

* `SMALL_AGENT` is `False` by default. A value other than `True` or `False` stops Django from starting.
* With `True`, an access request is due in 30 days instead of 15, under art. 14, III of the resolution. The other kinds have no legal deadline to double (ADR 0008).
* `lgpd.W002` warns when `SMALL_AGENT` is `True` and a declaration has a sensitive field. The hint explains that sensitive data is high risk when it comes with large scale or a significant effect on the rights of the data subjects, and that high-risk processing loses the differentiated treatment, including the doubled deadlines.
* The package does not check the revenue limits of art. 3, II and III, the general criteria of art. 4, I, or the other specific criteria of art. 4, II. Data of children will raise `lgpd.W002` too once models can be marked as holding it (#57, in 0.2). Whether the mark also covers adolescents is still open in #57.

### Consequences

* Good, because a project that does nothing gets the deadlines of a regular agent, which are never longer than its own.
* Good, because a project that turns the setting on with sensitive data learns at once why it may not apply.
* Neutral, because a project that concludes that its processing is not high risk silences `lgpd.W002` in `SILENCED_SYSTEM_CHECKS`, and that choice stays visible in its settings.
* Bad, because the package cannot confirm that the project is a small agent. A project that turns the setting on by mistake gets doubled deadlines and may miss the real ones.
* Bad, because the warning appears for any sensitive field, even when the processing is clearly not large scale.

### Confirmation

Tests cover the default, the validation of the setting, and `lgpd.W002` with and without sensitive fields.

## Pros and Cons of the Options

### A setting, on by default

* Good, because most companies that would install the package are small.
* Bad, because a project that is not a small agent would get deadlines twice as long as the law allows, without knowing it.

### A setting that the package turns off when sensitive fields are declared

* Good, because it cannot be ignored.
* Bad, because sensitive data alone is not high risk under art. 4. A small company that keeps a few health records would lose the doubled deadlines it is entitled to.

### No support for small agents

* Good, because it is simple.
* Bad, because small agents, likely most users of the package, would have to compute their own deadlines.

## Legal basis

Resolução CD/ANPD nº 2/2022, Annex I, as amended by Resolução CD/ANPD nº 15/2024:

* Art. 2, I: "agentes de tratamento de pequeno porte: microempresas, empresas de pequeno porte, startups, pessoas jurídicas de direito privado, inclusive sem fins lucrativos, nos termos da legislação vigente, bem como pessoas naturais e entes privados despersonalizados que realizam tratamento de dados pessoais, assumindo obrigações típicas de controlador ou de operador;"
* Art. 3, caput: "Não poderão se beneficiar do tratamento jurídico diferenciado previsto neste Regulamento os agentes de tratamento de pequeno porte que:"
  * I: "realizem tratamento de alto risco para os titulares, ressalvada a hipótese prevista no art. 8º;"
  * II: "aufiram receita bruta superior ao limite estabelecido no art. 3º, II, da Lei Complementar nº 123, de 2006 ou, no caso de startups, no art. 4º, § 1º, I, da Lei Complementar nº 182, de 2021; ou"
  * III: "pertençam a grupo econômico de fato ou de direito, cuja receita global ultrapasse os limites referidos no inciso II, conforme o caso."
* Art. 4, caput: "Para fins deste regulamento, e sem prejuízo do disposto no art. 16, será considerado de alto risco o tratamento de dados pessoais que atender cumulativamente a pelo menos um critério geral e um critério específico, dentre os a seguir indicados:"
  * I, a: "tratamento de dados pessoais em larga escala; ou"
  * I, b: "tratamento de dados pessoais que possa afetar significativamente interesses e direitos fundamentais dos titulares;"
  * II, d: "utilização de dados pessoais sensíveis ou de dados pessoais de crianças, de adolescentes e de idosos."
* Art. 14, caput: "Aos agentes de tratamento de pequeno porte será concedido prazo em dobro:"
  * I: "no atendimento das solicitações dos titulares referentes ao tratamento de seus dados pessoais, conforme previsto no art. 18, §§ 3º e 5º da LGPD, nos termos de regulamentação específica;"
  * III: "no fornecimento de declaração clara e completa, prevista no art. 19, II da LGPD;"
* Art. 15: "Os agentes de tratamento de pequeno porte podem fornecer a declaração simplificada de que trata o art. 19, I, da LGPD no prazo de até quinze dias, contados da data do requerimento do titular."

The resolution defines who is a small agent and what counts as high risk. It does not say how software records this, and only the controller can assess scale and effect.

Source: [Resolução CD/ANPD nº 2/2022, ANPD](https://www.gov.br/anpd/pt-br/acesso-a-informacao/institucional/atos-normativos/regulamentacoes_anpd/resolucao-cd-anpd-no-2-de-27-de-janeiro-de-2022), read on 2026-12-17.

## Answered questions

The resolution does not settle these points for software. The maintainer chose the defaults below on 2026-12-17. They are technical defaults, not legal advice, and should be reviewed by a lawyer before 1.0.

1. *Should the package decide whether processing is high risk?* No. It cannot measure scale or the effect on data subjects. It warns about the one specific criterion it can see, sensitive data, and leaves the assessment to the controller.
2. *Should the warning cover data of children, adolescents and elderly people, also listed in art. 4, II, d?* Children, yes, once models can be marked (#57, in 0.2). Adolescents depend on the open question in #57. The package has no way to tell that data belongs to an elderly person, so it does not warn about it.
