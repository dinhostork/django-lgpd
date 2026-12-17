# django-lgpd

A Django toolkit for the Brazilian data protection law (LGPD, Lei 13.709/2018): legal bases, consent records, data subject requests with due dates, erasure with retention rules, and an audit trail.

[Português](README.pt-BR.md)

> django-lgpd is a technical tool. It does not replace legal advice.

**Status:** planning. There is no release yet, and nothing here is ready for use.

## Why

Companies that process personal data in Brazil have to state a legal basis for it, prove consent, and answer requests from data subjects. django-lgpd turns those duties into model declarations, system checks and admin screens.

## Planned for 0.1

- Personal and sensitive fields declared on each model, with `manage.py check` failing on unclassified fields
- Purposes with their legal basis (arts. 7 and 11)
- Append-only consent records
- Confirmation, access and erasure requests with due dates
- Erasure with a preview and retention rules (art. 16)
- Anonymisers for names, email, CPF, phone, address, birth date and IP address
- An audit trail, and an admin to handle requests

The [milestones](https://github.com/dinhostork/django-lgpd/milestones) show what comes next. The reasons behind the design are in the [decision records](docs/adr/).

## Compatibility

The target is every Django version with official support (currently 5.2 LTS, 6.0 and 6.1), on Python 3.11 or later, with PostgreSQL and SQLite.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). To report a vulnerability, see [SECURITY.md](SECURITY.md).

## License

[MIT](LICENSE)
