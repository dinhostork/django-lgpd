# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- Installable package with the `django_lgpd` app, for Django 5.2 or later and Python 3.11 or later.
- Personal data declared on the model, in an inner `class PersonalData`, or in an `lgpd.py` file with `personal_data.register()` for models of other packages. Sensitive fields are marked with `Sensitive(...)`.
- `personal_data.declarations()` and `personal_data.get()` read the declarations, and `rows_for()` returns the rows of one person.
- The `SUBJECT_MODEL` key of the `LGPD` setting, for projects where the data subject is not the user model.
- The `LGPD` setting. Django does not start if it has an unknown key, and the error names the key.
