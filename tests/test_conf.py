import pytest
from django.core.exceptions import ImproperlyConfigured
from pytest_django import Settings

from django_lgpd import conf


def test_setting_is_optional(settings: Settings) -> None:
    assert not hasattr(settings, "LGPD")
    assert conf.get_config() == conf.DEFAULTS


def test_value_from_the_project_replaces_the_default(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(conf, "DEFAULTS", {"FIRST": 1, "SECOND": 2})
    settings.LGPD = {"SECOND": 3}

    assert conf.get_config() == {"FIRST": 1, "SECOND": 3}
    assert conf.DEFAULTS == {"FIRST": 1, "SECOND": 2}


def test_error_names_every_unknown_key_and_the_accepted_ones(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(conf, "DEFAULTS", {"KNOWN": 1})
    settings.LGPD = {"KNOWN": 1, "FOO": 1, "BAR": 1}

    with pytest.raises(ImproperlyConfigured) as error:
        conf.get_config()

    assert str(error.value) == (
        "Unknown key in the LGPD setting: 'FOO', 'BAR'. Accepted keys: 'KNOWN'."
    )


@pytest.mark.parametrize("value", [None, "SMALL_AGENT", ["SMALL_AGENT"]])
def test_setting_must_be_a_dictionary(settings: Settings, value: object) -> None:
    settings.LGPD = value

    with pytest.raises(ImproperlyConfigured, match="must be a dictionary"):
        conf.get_config()


def test_small_agent_is_off_by_default() -> None:
    assert conf.is_small_agent() is False


@pytest.mark.parametrize("value", [True, False])
def test_small_agent(settings: Settings, value: bool) -> None:
    settings.LGPD = {"SMALL_AGENT": value}
    assert conf.is_small_agent() is value


@pytest.mark.parametrize("value", ["yes", 1, None])
def test_small_agent_must_be_a_boolean(settings: Settings, value: object) -> None:
    settings.LGPD = {"SMALL_AGENT": value}

    with pytest.raises(ImproperlyConfigured) as error:
        conf.get_config()

    assert str(error.value) == f"LGPD['SMALL_AGENT'] must be True or False, not {value!r}."


@pytest.mark.parametrize("value", [0, -1, "15", 1.5, True, None])
def test_request_deadline_must_be_a_positive_integer(settings: Settings, value: object) -> None:
    settings.LGPD = {"REQUEST_DEADLINE_DAYS": value}

    with pytest.raises(ImproperlyConfigured) as error:
        conf.get_config()

    assert str(error.value) == (
        f"LGPD['REQUEST_DEADLINE_DAYS'] must be a positive integer, not {value!r}."
    )
