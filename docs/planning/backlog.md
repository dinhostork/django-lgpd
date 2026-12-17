# Backlog

Approved on 2026-12-17. Each story is a GitHub issue, and the issues are the source of truth. This file records the initial plan.

django-lgpd is a technical tool. It does not replace legal advice.

## Estimates and capacity

One story point is about one hour of focused work, with tests and documentation included. Capacity is 8 to 10 points per weekend. The estimates have not been tested against real work yet, so review them after the first weekend.

| Milestone | Weekends | Capacity | Planned |
|---|---|---|---|
| 0.1 | 6 | 48 to 60 | 54 |
| 0.2 | 3 | 24 to 30 | 30 |
| 0.3 | 3 | 24 to 30 | 29 |
| 0.4 | 3 | 24 to 30 | 27 |
| 1.0 | 2 | 16 to 20 | 18 |

### What was cut from 0.1

The full scope first planned for 0.1 adds up to 69 points and does not fit. These stories moved out, 15 points in total:

| Story | Points | Moved to | Why it can wait |
|---|---|---|---|
| AUD-2 Hash chain | 3 | 0.2 | The law does not require it, and the chain can start from the existing events |
| DOC-2 Documentation site | 3 | 0.2 | The README and Markdown pages cover the first release |
| SUB-3 Portability export | 2 | 0.2 | Art. 18, V depends on rules that the ANPD has not issued |
| SUB-4 Overdue command and signal | 2 | 0.2 | 0.1 already has `overdue()` and the admin filter |
| ADM-2 Consent and audit history in the admin | 2 | 0.2 | The data is recorded from 0.1 on and can be read through the API |
| ERA-6 Anonymisation of selected data | 2 | 0.3 | Belongs with blocking, which is in the same item of art. 18 |
| DOC-3 Admin GIF | 1 | 0.3 | Presentation only |

If the weekends turn out to have 8 hours, cut 6 more points, in this order: ERA-2 (2), CON-2 (1), ADM-1 (3). That leaves 48.

### Order of work for 0.1

| Weekend | Stories | Points |
|---|---|---|
| 1 | REG-1, REG-2, REG-3 | 10 |
| 2 | REG-4, REG-5, REG-6, AUD-1 | 9 |
| 3 | CON-1, CON-2, SUB-1, SUB-2 | 10 |
| 4 | ERA-1, ERA-2, ERA-3 | 10 |
| 5 | ERA-4, ERA-5 | 8 |
| 6 | ADM-1, DOC-1, REL-1 | 7 |

## Legal mapping

Checked on 2026-12-17 against the sources at the end of this section.

| Requirement | Source | Feature | Milestone |
|---|---|---|---|
| A legal basis for every operation | Art. 7, I to X | `LegalBasis`, `Purpose` | 0.1 |
| A separate list of legal bases for sensitive data | Art. 11, I and II, "a" to "g" | `SensitiveBasis`, `lgpd.E004` | 0.1 |
| Proof of consent, for specific purposes | Art. 8, caput, §§ 2 and 4 | `ConsentRecord`, text digest | 0.1 |
| Revocation at any time, free and easy | Art. 8, § 5; art. 18, IX | `consent.revoke()` | 0.1 |
| Confirmation and access: simplified format immediately, full statement within 15 days | Art. 19, I and II | `SubjectRequest`, `due_at` | 0.1 |
| The full statement shows origin, criteria and purpose, not only the data | Art. 19, II | Access report | 0.1 |
| Requests made by a legal representative | Art. 18, § 3 | `requested_by` | 0.1 |
| Elimination of data processed with consent, with exceptions | Art. 18, VI; art. 16 | `erase()`, retention rules | 0.1 |
| Anonymised data is no longer personal unless it can be reverted with reasonable effort | Art. 12 | Anonymisers kept apart from pseudonymisers | 0.1 |
| Security measures | Art. 46 | Audit trail. The rest is up to the project | 0.1, 0.2 |
| Full electronic copy when processing is based on consent or a contract | Art. 19, § 3 | JSON export | 0.2 |
| Portability to another supplier | Art. 18, V | JSON export, until the ANPD defines a format | 0.2 |
| Data of children and adolescents handled in their best interest | Art. 14, caput; Res. 2/2022, art. 4, II, d | Mark on the model, and checks. Whether it covers adolescents is open (#57) | 0.2 |
| Consent for children given by a parent or legal guardian, with reasonable verification | Art. 14, §§ 1 and 5 | `granted_by` and evidence | 0.2 |
| Record of processing operations, kept by controller and operator | Art. 37; Res. 2/2022, art. 9 | `lgpd_ropa` command | 0.3 |
| Correction | Art. 18, III | `RequestKind.CORRECTION` | 0.3 |
| Anonymisation and blocking of excessive or unlawful data | Art. 18, IV | Two request kinds | 0.3 |
| Information on who the data was shared with | Art. 18, VII | Recipients on `Purpose` | 0.3 |
| Information on refusing consent and its consequences | Art. 18, VIII | Field on `Purpose` | 0.3 |
| Telling recipients about correction, elimination, anonymisation or blocking | Art. 18, § 6 | Recipient notification | 0.3 |
| Opposition, and review of automated decisions | Art. 18, § 2; art. 20 | Two request kinds | 0.3 |
| Reply in electronic or printed form, as the subject chooses | Art. 19, § 2 | Printable report | 0.3 |
| Incident reported to the ANPD and to the subjects within 3 working days | Art. 48; Res. 15/2024, arts. 6 and 9 | `Incident` | 0.4 |
| Incident record kept for at least 5 years, even when not reported | Res. 15/2024, art. 10 | `Incident` | 0.4 |
| Elimination when processing ends | Arts. 15 and 16 | Automatic retention | 0.4 |

### Deadlines

The 15 days of art. 19, II apply only to confirmation and access. For the other rights, art. 18, § 5 says "nos prazos e nos termos previstos em regulamento", and no such regulation exists yet. The ANPD states this in its [FAQ, item 5.9](https://www.gov.br/anpd/pt-br/acesso-a-informacao/perguntas-frequentes), and the topic is in phase 1 of its 2025-2026 regulatory agenda. So the package:

* takes the deadline from a table by request kind, which the project can change in settings;
* uses 15 days as the default for the other kinds and labels it as project policy, not as a legal deadline;
* saves `due_at` and its source on the request, so that a future rule does not change requests already open.

| Case | Regular agent | Small agent | Source |
|---|---|---|---|
| Simplified confirmation or access | Immediately | Up to 15 days | Art. 19, I; Res. 2/2022, art. 15 |
| Full statement | 15 days | 30 days | Art. 19, II; Res. 2/2022, art. 14, III |
| Other rights | Not set by law | Doubled, once set | Art. 18, § 5; Res. 2/2022, art. 14, I |
| Public bodies | Set by specific laws | Not applicable | Art. 23, § 3 |

### Small agents

`SMALL_AGENT` defaults to `False`. Res. 2/2022, art. 3 excludes small companies that carry out high-risk processing. Under art. 4, that means one general criterion (large scale, or significant effect on fundamental rights) together with one specific criterion, such as the use of sensitive data or data of children, adolescents or elderly people. A check warns when the setting is on and sensitive fields are declared.

### Sources

* [Lei 13.709/2018, compiled text, Planalto](https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2018/lei/l13709compilado.htm)
* [Resolução CD/ANPD 2/2022, text as amended, ANPD](https://www.gov.br/anpd/pt-br/acesso-a-informacao/institucional/atos-normativos/regulamentacoes_anpd/resolucao-cd-anpd-no-2-de-27-de-janeiro-de-2022)
* [Resolução CD/ANPD 15/2024, Ministry of Justice digital library](https://bibliotecadigital.mj.gov.br/bitstream/1/12879/2/RES_ANPD_2024_15.html)
* [Enunciado CD/ANPD 1/2023, Ministry of Justice digital library](https://bibliotecadigital.mj.gov.br/bitstream/1/10215/2/Enunciado_ANPD_2023_1.html)
* [ANPD regulatory agenda 2025-2026, report for the first half of 2026](https://www.gov.br/anpd/pt-br/assuntos/regulacao/agenda-regulatoria-1/agenda-regulatoria-2025-2026/balanco-agenda-regulatoria-2025-2026-01-2026.pdf/@@display-file/file)

## Milestones

### 0.1 Answer a request from end to end

**Goal:** a data subject asks to see or erase their data, and the company answers within the deadline with a record of what it did. Only Django is required.

**Done when:**

* all 0.1 stories are closed and CI is green on the whole matrix, with at least 90% coverage;
* the example project in `tests/project/` goes through declaration, consent, access and erasure in one test;
* ADRs 0001 to 0004 are accepted;
* 0.1.0 is on PyPI, published first to TestPyPI.

### 0.2 Integrations and proof

**Goal:** projects can expose requests and consent through an API, run long erasures in the background, and detect changes in the audit trail.

**Done when:** `django-lgpd[drf,celery]` installs and is tested in CI, `lgpd_verify_audit` detects a row edited in the database, and the documentation site is online.

### 0.3 Every right in art. 18, and the record of processing

**Goal:** every item of art. 18 has a request kind or an API call, and the record required by art. 37 is generated from the code.

**Done when:** a test maps each item of art. 18 to its feature, and `lgpd_ropa` produces the full and the simplified record for the example project.

### 0.4 Incidents, tenants and retention

**Goal:** the package covers incident deadlines, projects with many controllers, and data whose processing has ended.

**Done when:** incident deadlines respect working days and holidays, one tenant cannot read the data of another, and expired data is erased by a scheduled command.

### 1.0 Stable

**Goal:** companies can rely on the API not changing.

**Done when:** the public API is documented and frozen, there is a written deprecation policy, upgrades from 0.4 are tested, and no open bug has the `priority:must` label.

## Labels

* **Type:** `type:feature`, `type:bug`, `type:docs`, `type:chore`
* **Area:** `area:registry`, `area:consent`, `area:subject-requests`, `area:erasure`, `area:audit`, `area:admin`, `area:docs`, `area:release`
* **Law:** `lgpd:art-7`, `lgpd:art-8`, `lgpd:art-11`, `lgpd:art-12`, `lgpd:art-14`, `lgpd:art-15`, `lgpd:art-16`, `lgpd:art-18`, `lgpd:art-19`, `lgpd:art-20`, `lgpd:art-37`, `lgpd:art-46`, `lgpd:art-48`
* **Priority:** `priority:must`, `priority:should`, `priority:could`
* **Other:** `good first issue`, `legal-question`

# Stories

The line under each title gives milestone, points, priority and law.

## Epic: Registry

### REG-1 Installable package skeleton
0.1 · 3 points · must

As a developer integrating django-lgpd, I want to install the package and add it to `INSTALLED_APPS`, so that I can start using it without extra dependencies.

* Given a project with Django 5.2 or later, when I install the package and run `manage.py check`, then there are no errors.
* Given an unknown key in the `LGPD` setting, when Django starts, then the error names the key.
* Given a clone of the repository, when I run `pre-commit run --all-files`, then ruff and mypy pass.

### REG-2 Test matrix in CI
0.1 · 2 points · must

As a developer integrating django-lgpd, I want each release tested on the versions I use, so that upgrades do not surprise me.

* Given a pull request, when CI runs, then it tests Django 5.2 on Python 3.11 to 3.14, 6.0 on 3.12 to 3.14 and 6.1 on 3.12 to 3.15, each on PostgreSQL and SQLite.
* Given coverage below 90%, when CI runs, then it fails.
* Given a new version of a dependency, when Dependabot runs, then it opens a pull request.

### REG-3 Declare personal data
0.1 · 5 points · must · ADR 0002

As a developer integrating django-lgpd, I want to declare personal and sensitive fields on each model, so that the package knows what to export and erase.

* Given a model with `class PersonalData`, when the app loads, then the registry lists its fields, anonymisers and subject path.
* Given `auth.User`, when I call `personal_data.register()` in `lgpd.py`, then it is treated like any other declared model.
* Given a subject path that crosses two relations, when I ask for a person's rows, then I get the rows of that person only.
* Given a model that inherits from an abstract base with a declaration, when the app loads, then the fields of both are registered.

### REG-4 Fail the check on unclassified fields
0.1 · 2 points · must · ADR 0002

As a developer integrating django-lgpd, I want `manage.py check` to fail when a field has no classification, so that new personal data does not go unnoticed.

* Given a declared model with a field in neither list, when I run the check, then it reports `lgpd.E001` with the model and the field.
* Given a misspelled field name or an invalid subject path, when I run the check, then it reports `lgpd.E002` or `lgpd.E003`.
* Given an undeclared model with a relation to the subject model, when I run the check, then it reports `lgpd.W001`.
* Given my own test suite, when I call `assert_all_fields_classified()`, then it fails in the same cases as `lgpd.E001`.

### REG-5 Register purposes with a legal basis
0.1 · 3 points · must · Art. 7, I to X; art. 8, § 4

As a DPO, I want each purpose to have a legal basis and a list of fields, so that I can justify every use of personal data.

* Given an app with an `lgpd.py` file, when Django starts, then its purposes are discovered as `admin.py` is.
* Given a purpose without a legal basis, when it is registered, then an error is raised.
* Given a change to a purpose in the code, when I run `migrate`, then the `Purpose` table is updated and removed purposes are marked inactive, not deleted.
* Given a personal field that no purpose uses, when I run the check, then it reports `lgpd.W003`.

### REG-6 Check the legal basis of sensitive data
0.1 · 2 points · should · Art. 11, I and II; Res. 2/2022, arts. 3 and 4

As a DPO, I want purposes that use sensitive fields to state a basis from art. 11, so that the bases of art. 7 are not used by mistake.

* Given a purpose with a sensitive field and no `sensitive_basis`, when I run the check, then it reports `lgpd.E004`.
* Given `SMALL_AGENT = True` and at least one sensitive field, when I run the check, then `lgpd.W002` explains that high-risk processing loses the doubled deadlines.

### REG-7 Generate the record of processing operations
0.3 · 5 points · must · Art. 37

As a DPO, I want a command that generates the record of processing operations from the code, so that it does not go out of date.

* Given registered purposes, when I run `lgpd_ropa --format=json` or `--format=csv`, then each purpose appears with its legal basis, fields, sensitive fields, recipients and retention.
* Given a purpose based on legitimate interest, when the record is generated, then that purpose is highlighted.
* Given a record saved in the repository, when I run `lgpd_ropa --check`, then it fails if the record no longer matches the code.

### REG-8 Simplified record for small agents
0.3 · 2 points · should · Art. 37; Res. 2/2022, art. 9

As a DPO of a small company, I want the record in the simplified model of the ANPD, so that I only fill in what is required of me.

* Given `SMALL_AGENT = True`, when I run `lgpd_ropa --simplified`, then the output has the fields of the ANPD model.
* Given information that the code does not have, when the record is generated, then the empty fields are listed.

### REG-9 Declare recipients of shared data
0.3 · 3 points · must · Art. 18, VII; art. 9, V

As a data subject, I want to know who received my data, so that I can contact them.

* Given a purpose with `recipients`, when I request information on sharing, then the reply lists each recipient and the purpose.
* Given no recipients, when I make the request, then the reply says that the data is not shared.

### REG-10 Support more than one controller
0.4 · 8 points · should · Art. 5, VI; art. 18, caput

As a developer integrating django-lgpd, I want purposes, requests and consent separated by tenant, so that each controller answers only for its own subjects.

* Given two tenants, when one lists its requests, then it does not see those of the other.
* Given the same person in two tenants, when one erases the data, then the data in the other is untouched.
* Given a project with a single controller, when I upgrade, then I do not have to change any code.

Split this story before starting it.

### REG-11 Mark models that hold data of children
0.2 · 2 points · should · Art. 14, caput and § 1; Res. 2/2022, art. 4, II, d · ADR 0002

As a DPO, I want to mark the models that hold data of children, so that the rules of art. 14 are not missed.

* Given a `PersonalData` declaration, or a `personal_data.register()` call, when I mark the model as holding data of children, then the registry exposes the mark.
* Given a marked model and a purpose that uses its fields but is not marked for children, when I run the check, then a warning names the model and the purpose.
* Given `SMALL_AGENT = True` and a marked model, when I run the check, then `lgpd.W002` is reported even if no field is sensitive.
* Given a model without the mark, when I run the check, then nothing changes.

## Epic: Consent

### CON-1 Record consent and revocation
0.1 · 3 points · must · Art. 8, caput, §§ 2, 4 and 5; art. 18, IX · ADR 0003

As a DPO, I want every grant and revocation stored as a record that the API cannot change, so that I can prove consent.

* Given a registered text version, when I call `consent.grant(user, "newsletter", text_version="2026-12", request=request)`, then a record stores the action, version, digest, time, IP address and user agent.
* Given an unregistered version, when I call `grant()`, then it raises an error and stores nothing.
* Given an active consent, when I call `consent.revoke()`, then `consent.has()` returns `False` and both records exist.
* Given an existing record, when I call `save()`, `delete()` or a queryset `update()` or `delete()`, then an error is raised.
* Given a successful grant or revocation, when the transaction commits, then `consent_granted` or `consent_revoked` is sent.

### CON-2 Require consent in a view
0.1 · 1 point · should · Art. 7, I; art. 8, § 5 · good first issue

As a developer integrating django-lgpd, I want a `@consent.required("newsletter")` decorator, so that a view does not run without consent.

* Given a user with active consent, when the view is called, then it runs.
* Given a user without consent or who revoked it, when the view is called, then the reply is 403, or a redirect if one is configured.
* Given an async view, when it is decorated, then it works in the same way.

### CON-3 Consent given by a guardian
0.2 · 2 points · must · Art. 14, §§ 1 and 5

As a DPO, I want to record which parent or legal guardian consented for a child, so that I can show that the right person agreed.

* Given a purpose marked for children, when I call `grant()` without `granted_by`, then it raises an error.
* Given `granted_by` with the relationship and the verification method, when I call `grant()`, then both are stored in the record.
* Given the documentation page on children, when I read it, then it cites Enunciado CD/ANPD 1/2023, under which the other bases of arts. 7 and 11 may also apply if the best interest of the child prevails.

### CON-4 Consent through the REST API
0.2 · 3 points · should · Art. 8, § 5

As a data subject, I want to see and revoke my consents in the app I use, so that revoking is as easy as granting.

* Given the `drf` extra, when I list my consents, then I see each purpose, its text and its state.
* Given an active consent, when I revoke it through the API, then the effect is the same as calling `consent.revoke()`.
* Given another user's consent, when I try to read it, then the reply is 404.

### CON-5 Protect records in the database
1.0 · 3 points · should · Art. 8, § 2

As a DPO, I want the database to refuse changes to consent records, so that raw SQL cannot alter the proof.

* Given PostgreSQL or SQLite, when an `UPDATE` or `DELETE` runs on the table, then a trigger rejects it.
* Given a project that cannot use triggers, when it disables them in settings, then migrations still run.

## Epic: Subject requests

### SUB-1 Open a request with a deadline
0.1 · 3 points · must · Art. 18, §§ 3 to 5; art. 19; Res. 2/2022, arts. 14 and 15

As a data subject, I want my request registered with a due date, so that the company cannot forget it.

* Given a regular agent, when an access request is opened, then `due_at` is 15 days later and its source is "art. 19, II".
* Given a small agent, when an access request is opened, then `due_at` is 30 days later.
* Given an erasure request, when it is opened, then the deadline comes from settings and its source is "project policy".
* Given a request made by a representative, when it is opened, then `requested_by` is stored.
* Given a request past its due date, when I call `subject_requests.overdue()`, then it is listed.
* Given a request that cannot be fulfilled, when it is refused, then a reason is required (art. 18, § 4).

### SUB-2 Confirm processing and give access
0.1 · 3 points · must · Art. 18, I and II; art. 19, I and II

As a data subject, I want to know whether the company has my data and receive it with its purposes, so that I understand how it is used.

* Given a person with data, when I call `subject_requests.summary(user)`, then it returns at once which kinds of data exist, without the values.
* Given an access request, when I call `req.fulfil()`, then the report has the data, its origin, the purposes, the legal bases and the criteria.
* Given a person without data, when the request is fulfilled, then the report states that there is no record.
* Given a person with 10 or 1,000 rows, when the report is generated, then the number of queries is the same.

### SUB-3 Export data as JSON
0.2 · 2 points · must · Art. 18, V; art. 19, § 3

As a data subject, I want my data in a file that other systems can read, so that I can take it to another company.

* Given a portability request, when it is fulfilled, then I receive a JSON file with a versioned and documented schema.
* Given data that has been anonymised, when the file is generated, then it is left out (art. 18, § 7).
* Given data whose legal basis is neither consent nor a contract, when the file is generated under art. 19, § 3, then the report says why it was left out.

### SUB-4 Warn about overdue requests
0.2 · 2 points · should · Art. 19, II

As a DPO, I want to be told when a request is close to or past its deadline, so that I can act in time.

* Given a request past its deadline, when `lgpd_check_deadlines` runs, then `request_overdue` is sent once for that request.
* Given `--days=3`, when the command runs, then it also lists requests due within 3 days.

### SUB-5 Requests through the REST API
0.2 · 5 points · should · Art. 18, §§ 3 and 5

As a data subject, I want to open and follow my requests in the app, so that I do not depend on email.

* Given the `drf` extra, when I open a request through the API, then I receive its kind, status and due date.
* Given a fulfilled access request, when I download the report, then only I can do so.
* Given many requests in a short time, when the limit is reached, then the API replies 429.
* Given the package without the `drf` extra, when it is imported, then nothing from DRF is loaded.

### SUB-6 Correct data
0.3 · 3 points · must · Art. 18, III

As a data subject, I want to ask for wrong data to be corrected, so that decisions about me use correct data.

* Given a correction request with a field and a new value, when the operator approves it, then the value is validated by the model and saved.
* Given a correction, when it is saved, then the audit event stores the field name, but not the values.

### SUB-7 Explain the refusal of consent
0.3 · 1 point · should · Art. 18, VIII · good first issue

As a data subject, I want to know whether I can refuse consent and what happens if I do, so that my choice is free.

* Given a purpose based on consent without `refusal_consequences`, when I run the check, then it reports a warning.
* Given a request for this information, when it is fulfilled, then the reply shows the text for each purpose.

### SUB-8 Opposition and review of automated decisions
0.3 · 2 points · should · Art. 18, § 2; art. 20

As a data subject, I want to object to processing or ask for a review of an automated decision, so that a person looks at my case.

* Given an opposition request, when it is opened, then it must name a purpose whose basis is not consent.
* Given a request for review, when it is fulfilled, then the criteria and procedures used are required in the reply.

### SUB-9 Printable report
0.3 · 2 points · should · Art. 19, § 2 · good first issue

As a data subject, I want to receive the access report on paper, so that I can read it without a computer.

* Given an access report, when the operator chooses the printed form, then an HTML page ready for printing is generated.

## Epic: Erasure

### ERA-1 Anonymise names, emails and CPF
0.1 · 3 points · must · Art. 12; art. 5, XI · ADR 0004

As a developer integrating django-lgpd, I want ready-made anonymisers, so that I do not write my own for the most common fields.

* Given any input generated by Hypothesis, when it is anonymised, then the output differs from the input and fits the field's `max_length`.
* Given two calls with the same input, when they run, then the output does not depend on the input.
* Given a unique column, when many rows are anonymised, then there is no collision.
* Given `anon.CPF()`, when it runs, then the check digits are wrong, so that the number cannot belong to a real person. `anon.CPF(valid=True)` is an option.
* Given a subclass of `anon.Anonymizer`, when it is declared on a field, then it works like the built-in ones.

### ERA-2 Anonymise phone, address, birth date and IP
0.1 · 2 points · should · Art. 12 · good first issue

As a developer integrating django-lgpd, I want anonymisers for other common fields, so that most models need no custom code.

* Given a Brazilian phone number or address, when it is anonymised, then the output keeps the format.
* Given a birth date, when `anon.KeepYear()` runs, then only the year remains, and the documentation explains the risk of identifying someone by combining fields.
* Given an IPv4 or IPv6 address, when it is anonymised, then the output is an address of the same family from a range reserved for documentation.

### ERA-3 Preview an erasure
0.1 · 5 points · must · Art. 18, VI · ADR 0004

As a DPO, I want to see what will be erased and what will stay, so that I can review it before the irreversible step.

* Given a person with rows in a chain of models, when I call `erase(user, dry_run=True)`, then `report.affected` counts the rows per model and no data changes.
* Given a related model without a declaration, when the report is generated, then it appears in `report.uncovered`.
* Given relations with `SET_NULL`, `DO_NOTHING` or `PROTECT`, when the report is generated, then the declared rows are included.
* Given 10 or 1,000 rows, when the report is generated, then the number of queries is the same.

### ERA-4 Retain what the law allows
0.1 · 3 points · must · Art. 16, I to IV; art. 18, VI · ADR 0004

As a DPO, I want to declare why and for how long data must stay, so that an erasure request does not break a legal obligation.

* Given a rule that cites an item of art. 16 and a period still running, when I preview the erasure, then the field is in `report.retained` with the item and the end date.
* Given a rule whose period has ended, when I preview the erasure, then the field is in `report.affected`.
* Given a field used by an active purpose whose basis is not consent, when I preview the erasure, then it is retained and the report names the purpose.
* Given a rule without an item of art. 16, when it is declared, then an error is raised.

### ERA-5 Execute the erasure
0.1 · 5 points · must · Art. 18, VI and § 6 · ADR 0004

As a data subject, I want my data erased completely or not at all, so that no part is left behind.

* Given a preview, when I call `erase(user)`, then the plan is computed again under a lock and executed in one transaction.
* Given an error halfway, when the transaction fails, then no data has changed.
* Given a person already erased, when I call `erase(user)` again, then no data changes.
* Given a successful erasure, when the transaction commits, then `subject_erased` is sent with the report.
* Given an erasure request, when I call `req.fulfil()`, then the request is closed and linked to the report.

### ERA-6 Anonymise selected data
0.3 · 2 points · must · Art. 18, IV

As a data subject, I want excessive or unlawful data anonymised without erasing everything, so that I can keep using the service.

* Given a request with a list of fields, when it is fulfilled, then only those fields change.
* Given a field that has to be retained, when the request is fulfilled, then the reply explains why it stayed.

### ERA-7 Run erasures in the background
0.2 · 3 points · should

As a developer integrating django-lgpd, I want long erasures to run in Celery, so that the request does not time out.

* Given the `celery` extra, when I call `erase.delay(user)`, then the task starts only after the current transaction commits.
* Given a task that runs twice, when the second one finishes, then the result is the same.
* Given the package without the `celery` extra, when it is imported, then nothing from Celery is loaded.

### ERA-8 Delete rows instead of overwriting
0.2 · 3 points · should · Art. 5, XIV; art. 18, VI · ADR 0004

As a developer integrating django-lgpd, I want some models to have their rows deleted, so that no empty rows remain.

* Given `on_erase = "delete"`, when I preview the erasure, then the report includes the rows that the deletion would cascade to.
* Given a `PROTECT` relation that blocks the deletion, when I preview the erasure, then the report names it and no error is raised.

### ERA-9 Block data
0.3 · 5 points · must · Art. 18, IV; art. 5, XIII

As a data subject, I want the use of my data suspended while a problem is investigated, so that it causes no more harm.

* Given blocked data, when the project calls `blocking.is_blocked(user, purpose)`, then it returns `True`.
* Given blocked data, when it is unblocked, then the original data is unchanged and both actions are in the audit trail.

### ERA-10 Notify recipients
0.3 · 3 points · must · Art. 18, § 6

As a DPO, I want the companies that received the data to be told about corrections and erasures, so that they do the same.

* Given recipients of the affected fields, when the data is erased, corrected, anonymised or blocked, then one pending notification is created for each.
* Given a notification that is impossible or needs disproportionate effort, when it is closed, then a reason is required.

### ERA-11 Erase data when processing ends
0.4 · 5 points · must · Arts. 15 and 16

As a DPO, I want expired data erased by a scheduled command, so that we do not keep it longer than necessary.

* Given a purpose with a retention period, when `lgpd_apply_retention --dry-run` runs, then it lists the data whose period has ended.
* Given the command without `--dry-run`, when it runs, then it uses the same engine and audit trail as `erase()`.

### ERA-12 Repeat erasures after a restore
0.4 · 3 points · should · Art. 18, VI; art. 46

As a DPO, I want erasures repeated after a backup is restored, so that erased data does not come back.

* Given a restored backup and an exported list of erasures, when `lgpd_replay_erasures` runs, then those people are erased again.
* Given the exported list, when I read it, then it has identifiers and dates and no other personal data.

### ERA-13 Handle subjects with many rows
1.0 · 2 points · should

As a developer integrating django-lgpd, I want known limits for large erasures, so that I can plan them.

* Given 100,000 rows for one person, when the benchmark runs, then memory use does not grow with the number of rows.
* Given the benchmark results, when I read the documentation, then they are published with the environment used.

## Epic: Audit

### AUD-1 Record every action
0.1 · 2 points · must · Art. 46; art. 6, X

As a DPO, I want each action of the package recorded, so that I can show what was done and by whom.

* Given a consent, request or erasure, when it succeeds, then one `AuditEvent` is written in the same transaction.
* Given an audit event, when I read it, then it has model and field names, but not the values of personal data.
* Given an existing event, when the API tries to change or delete it, then an error is raised.

### AUD-2 Detect changes in the trail
0.2 · 3 points · should · Art. 46; art. 6, X

As a DPO, I want events chained with an HMAC, so that I notice if someone edits the trail in the database.

* Given an event edited, removed or reordered with raw SQL, when `lgpd_verify_audit` runs, then it fails and names the first invalid event.
* Given simultaneous writes on PostgreSQL, when they finish, then the chain is valid and has no forks.
* Given events written by 0.1, when I upgrade, then the chain starts after them and records how many there were.
* Given the documentation, when I read it, then it states the limits: whoever has the key can rebuild the chain, and removing the latest events is only detected by comparing with a saved hash.

### AUD-3 Record incidents
0.4 · 5 points · must · Art. 48; Res. 15/2024, arts. 5 and 10

As a DPO, I want to record every security incident, so that I can justify what was reported and what was not.

* Given a new incident, when it is saved, then the items of Res. 15/2024, art. 10, § 1 are required.
* Given an incident that was not reported, when it is closed, then the reason is required.
* Given an incident recorded less than 5 years ago, when someone tries to delete it, then an error is raised.

### AUD-4 Calculate incident deadlines
0.4 · 3 points · must · Art. 48, § 1; Res. 15/2024, arts. 6 and 9

As a DPO, I want the incident deadlines calculated in working days, so that I report in time.

* Given the date on which the controller learned that personal data was affected, when the incident is saved, then the deadlines for the ANPD and for the subjects are 3 working days later.
* Given a small agent, when the incident is saved, then both deadlines are 6 working days.
* Given a communication already sent, when I see the incident, then it shows the 20 working days to add information, doubled for small agents.
* Given a national holiday in the period, when the deadline is calculated, then the holiday is not counted.

### AUD-5 Prepare the incident communications
0.4 · 3 points · should · Res. 15/2024, art. 6, § 2 and art. 9

As a DPO, I want the content of the communications generated from the record, so that nothing required is missing.

* Given a complete incident, when I generate the text for the ANPD, then it has the items of art. 6, § 2, to be copied into the ANPD form.
* Given a complete incident, when I generate the text for the subjects, then it has the items of art. 9.
* Given missing information, when the text is generated, then the missing items are listed.

### AUD-6 Rotate the audit key
1.0 · 3 points · should · Art. 46

As a developer integrating django-lgpd, I want to change the HMAC key, so that a leaked key does not invalidate the whole trail.

* Given a new key, when it is configured with the old one, then new events use the new key and old events are still verified.

## Epic: Admin

### ADM-1 Handle requests in the admin
0.1 · 3 points · must · Art. 18; art. 19

As a DPO, I want to handle requests in the Django admin, so that I do not need a developer for each one.

* Given open requests, when I open the list, then I see kind, status and due date, and I can filter the overdue ones.
* Given an erasure request, when I click to fulfil it, then I see the preview and have to confirm.
* Given a user without the specific permission, when they open the request, then they cannot fulfil it or download the report.
* Given a downloaded report, when the download finishes, then an audit event records who downloaded it.

### ADM-2 Consult consent and audit history
0.2 · 2 points · should · Art. 8, § 2

As a DPO, I want to look up the consent and audit history of a person, so that I can answer questions and inspections.

* Given a person, when I search for them, then I see their consent records in order, with the version of the text.
* Given any record, when I open it, then there is no option to edit or delete it.

## Epic: Docs

### DOC-1 README and first guide
0.1 · 2 points · must

As a developer integrating django-lgpd, I want a short guide, so that I can decide in a few minutes whether the package suits me.

* Given a new project, when I follow the guide, then I reach a working erasure preview.
* Given the README in English or Portuguese, when I read it, then it says that the package does not replace legal advice.
* Given the page "LGPD for developers", when I look for an article, then I find the feature that covers it or a note that none does.

### DOC-2 Documentation site
0.2 · 3 points · should

As a developer integrating django-lgpd, I want a documentation site with an API reference, so that I find answers without reading the code.

* Given a merge to `main`, when CI finishes, then the MkDocs Material site is published on GitHub Pages.
* Given a broken internal link, when the site is built, then CI fails.

### DOC-3 Show the admin in the README
0.3 · 1 point · could

As a developer integrating django-lgpd, I want to see a request being handled, so that I understand the package before installing it.

* Given the README, when I open it on GitHub, then a GIF with fictional data shows an erasure request from preview to completion.

### DOC-4 Article about the package
1.0 · 3 points · could

As a developer integrating django-lgpd, I want an article in English about its design, so that I can learn from its decisions.

* Given the published article, when I read it, then it links the ADRs and a working example.

### DOC-5 Talk proposal
1.0 · 2 points · could

As a developer integrating django-lgpd, I want to hear about the package at an event, so that I can ask questions to the maintainer.

* Given an open call for papers, when the proposal is submitted, then it has a title, a summary and an outline.

## Epic: Release

### REL-1 Publish 0.1.0
0.1 · 2 points · must

As a developer integrating django-lgpd, I want releases on PyPI built from the repository, so that I can trust what I install.

* Given a version tag, when the workflow runs, then it publishes to TestPyPI, installs the package from there and runs a smoke test.
* Given a successful smoke test, when I approve the environment, then the same files are published to PyPI through Trusted Publishing, with no stored token.
* Given a release, when I open the changelog, then it has an entry for that version.

### REL-2 Freeze the public API
1.0 · 3 points · must

As a developer integrating django-lgpd, I want to know which parts are public and how they change, so that I can upgrade safely.

* Given a change to a public name, when the API test runs, then it fails until the change is documented.
* Given a deprecated name, when I use it, then I get a warning that tells me the version in which it will be removed.

### REL-3 Publish 1.0
1.0 · 2 points · must

As a developer integrating django-lgpd, I want a tested upgrade path to 1.0, so that I can adopt it without losing records.

* Given a 0.4 database with data, when I run the 1.0 migrations, then the consent records and the audit chain remain valid.
