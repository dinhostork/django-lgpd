# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- Installable package with the `django_lgpd` app, for Django 5.2 or later and Python 3.11 or later.
- Personal data declared on the model, in an inner `class PersonalData`, or in an `lgpd.py` file with `personal_data.register()` for models of other packages. Sensitive fields are marked with `Sensitive(...)`.
- `personal_data.declarations()` and `personal_data.get()` read the declarations, and `rows_for()` returns the rows of one person.
- System checks: `lgpd.E001` for a field without classification, `lgpd.E002` for an invalid name, `lgpd.E003` for an invalid `subject` path and `lgpd.W001` for a model without a declaration.
- `django_lgpd.testing.assert_all_fields_classified()`, to check the classification in the tests of a project.
- Purposes registered in `lgpd.py` with `purposes.register()`, each with a legal basis from `LegalBasis` (art. 7, I to X) and the personal fields it uses. `purposes.get()` and `purposes.registered()` read them.
- The `Purpose` table, which `migrate` keeps in step with the registered purposes. Purposes removed from the code are marked inactive, not deleted.
- System checks: `lgpd.E005` for a field of a purpose that does not exist or is not personal, and `lgpd.W003` for a personal field that no purpose uses.
- `sensitive_basis` in `purposes.register()`, with a basis from `SensitiveBasis` (art. 11, I and II). `lgpd.E004` reports a purpose that uses a sensitive field without it.
- The `SMALL_AGENT` key of the `LGPD` setting, `False` by default, for small agents under Res. CD/ANPD 2/2022. With `True`, `lgpd.W002` warns if sensitive fields are declared, because high-risk processing loses the doubled deadlines.
- The `SUBJECT_MODEL` key of the `LGPD` setting, for projects where the data subject is not the user model.
- The `LGPD` setting. Django does not start if it has an unknown key, and the error names the key.
- The `AuditEvent` table, an append-only audit trail. Each event names the action, the actor, the data subject, the object and the fields, never the values of personal data. Changing or deleting an event through the ORM raises `django_lgpd.exceptions.AppendOnlyError`.
- `migrate` writes an `AuditEvent` for each purpose it creates, changes, deactivates or reactivates, with the old and new values, in the same transaction.
- Consent records: `consent.grant()`, `consent.revoke()` and `consent.has()`. Each grant or revocation adds a `ConsentRecord` with the purpose, the version and SHA-256 of the text shown, and, when `request` is passed, the IP address and user agent. Records cannot be changed or deleted through the ORM, and each one writes an `AuditEvent`.
- `texts` in `purposes.register()`, with each version of the text shown to ask for consent. Only for a purpose based on consent.
- The `@consent.required()` decorator, for sync and async views. Without an active consent to the purpose, the reply is 403, or a redirect to `redirect_url`. `get_subject` finds the data subject when it is not the user.
- Data subject requests: `subject_requests.open()` registers an access or erasure request with its due date and the source of the deadline. Access is due in 15 days (art. 19, II), or 30 for small agents. `received_at` sets when the request was made, and `requested_by` names a legal representative.
- `SubjectRequest.refuse()`, which requires a reason (art. 18, § 4), and `subject_requests.overdue()`, which lists the open requests past their due date. Opening and refusing write an `AuditEvent`.
- `subject_requests.summary()`, which returns at once the kinds of data that exist about a person, without the values (art. 19, I).
- `SubjectRequest.fulfil()`, which closes an access request and returns an `AccessReport` with the data, its origin, the purposes, the legal bases and the criteria (art. 19, II), or says that there is no record. The report is not stored. It writes an `AuditEvent` with the names of the fields, never the values.
- `origin` in the personal data declaration and `criteria` in `purposes.register()`, for the access report. `lgpd.W004` and `lgpd.W005` warn when they are missing.
- The `REQUEST_DEADLINE_DAYS` key of the `LGPD` setting, 15 by default, for requests without a deadline in the law, such as erasure.
- The `consent_granted` and `consent_revoked` signals in `django_lgpd.signals`, sent after the transaction commits.
