---
status: accepted
date: 2026-12-17
decision-makers: dinhostork
---

# Record architecture decisions

## Context and Problem Statement

django-lgpd makes technical choices that depend on the reading of a law. The text of the law changes, and the Brazilian data protection authority (ANPD) still has to regulate parts of it. How do we keep track of why a decision was made, and which legal text it was based on?

## Decision Drivers

* A reader must be able to check a decision against the legal text without asking the author.
* When the law or a resolution changes, we must find the decisions it affects.
* One person maintains the project, so the process has to be cheap.

## Considered Options

* Architecture Decision Records in the repository, in MADR format
* GitHub Discussions or wiki pages
* No formal record, only commit messages and pull requests

## Decision Outcome

We chose "Architecture Decision Records in the repository, in MADR format", because the records are versioned and reviewed together with the code they explain.

Rules:

* Files live in `docs/adr/`, named `NNNN-title.md`, one per relevant decision.
* Each record has a "Legal basis" section with the article and item, the quoted passage in Portuguese, the link to the official source and the date it was read. If the law does not settle the question, the record says so.
* Doubts about legal interpretation go to "Open questions" and are answered by the maintainer before the status becomes `accepted`.
* An accepted record is not rewritten. A new record supersedes it.

### Consequences

* Good, because searching for an article number in `docs/adr/` lists every decision that depends on it.
* Good, because contributors see the reasons before they propose a change.
* Bad, because each decision that touches the law requires reading the official text again.

### Confirmation

The pull request template asks whether the change needs an ADR and whether the legal basis was checked.

## Legal basis

The law does not require software projects to record design decisions. The closest provision is the accountability principle, which applies to the processing agent (the company that uses the package), not to this project.

* Lei 13.709/2018, art. 6, X: "responsabilização e prestação de contas: demonstração, pelo agente, da adoção de medidas eficazes e capazes de comprovar a observância e o cumprimento das normas de proteção de dados pessoais e, inclusive, da eficácia dessas medidas."

Source: [Lei 13.709/2018, compiled text, Planalto](https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2018/lei/l13709compilado.htm), read on 2026-12-17.

## More Information

Template: [MADR](https://adr.github.io/madr/). The "Legal basis" and "Open questions" sections are additions of this project.
