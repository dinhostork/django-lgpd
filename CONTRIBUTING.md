# Contributing

Thank you for your interest in django-lgpd. The repository is in English. If you prefer, you can open an issue in Portuguese.

## Before you start

- Look for an existing [issue](https://github.com/dinhostork/django-lgpd/issues), or open one. Every change starts from an issue.
- For anything larger than a small fix, wait for an answer on the issue before writing code.

## Workflow

1. Create a branch named `type/number-description`, for example `feat/12-consent-records`.
2. Use [Conventional Commits](https://www.conventionalcommits.org/), for example `feat: record consent revocation`.
3. Update `CHANGELOG.md` under "Unreleased" if users will notice the change.
4. Open a small pull request with `Closes #12` in the description. CI must pass. Pull requests are squashed when merged.

Dependabot pull requests are the exception: they need no issue and no milestone.

## Development setup

You need Python 3.11 or later and pip 25.1 or later. In a virtual environment, at the root of the repository:

```console
pip install --editable . --group dev
pre-commit install
```

Run the tests and the checks before pushing:

```console
pytest
pre-commit run --all-files
```

CI runs the tests on every supported combination of Django and Python, on SQLite and PostgreSQL, and fails if coverage is below 90%. To measure coverage as CI does:

```console
pytest --cov
```

The tests use SQLite by default. To run them on PostgreSQL 15 or later:

```console
docker run --rm --detach --publish 127.0.0.1:5432:5432 --env POSTGRES_PASSWORD=postgres postgres:15
TEST_DATABASE=postgresql PGHOST=localhost PGUSER=postgres PGPASSWORD=postgres pytest
```

ruff and mypy run inside pre-commit, so their versions are set in `.pre-commit-config.yaml`. The tests use the small Django project in `tests/project/`.

## Changes that touch the law

- Read the official text first: the [compiled law](https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2018/lei/l13709compilado.htm) and the [ANPD resolutions](https://www.gov.br/anpd/pt-br/acesso-a-informacao/institucional/atos-normativos/regulamentacoes_anpd). Do not cite an article from memory or from a summary.
- Quote the passage in Portuguese, with the link and the date you read it.
- A relevant decision needs a record in `docs/adr/` with a "Legal basis" section. If the text leaves room for doubt, write it as an open question.

## Test data

Never use real personal data in tests, issues or screenshots.
