"""Configuration/CLI guard unit tests, no database proof claimed."""

from pathlib import Path

import pytest
from evidoc.auth.config import AuthPolicy
from evidoc.auth.manage import create_identity, require_local_identity_creation
from evidoc.core.config import Settings
from pydantic import SecretStr, ValidationError


@pytest.mark.parametrize(
    "origin,allowed",
    [
        ("https://example.com", False),
        ("http://127.0.0.1:5173", True),
        ("http://localhost", True),
        ("HTTPS://example.com", False),
    ],
)
def test_auth_cookie_policy_is_explicit(origin: str, allowed: bool) -> None:
    policy = AuthPolicy(origin, allowed)
    assert policy.secure == origin.lower().startswith("https:")


@pytest.mark.parametrize(
    "origin", ["http://example.com", "https://account@example.com", "https://example.com/path"]
)
def test_auth_cookie_policy_rejects_unsafe_origin(origin: str) -> None:
    with pytest.raises(ValueError):
        AuthPolicy(origin)


def test_development_identity_requires_explicit_local_scope() -> None:
    settings = Settings(
        _env_file=None,
        db_password=SecretStr("unit-only-value-" * 4),
        auth_origin="http://127.0.0.1:5173",
        auth_allow_http_loopback=True,
    )
    require_local_identity_creation(settings, True)
    with pytest.raises(ValueError):
        require_local_identity_creation(settings, False)
    for update in (
        {"environment": "test"},
        {"auth_origin": "https://example.com"},
        {"db_host": "remote.invalid"},
    ):
        with pytest.raises(ValueError):
            require_local_identity_creation(settings.model_copy(update=update), True)


def test_disposable_database_name_requires_test_environment() -> None:
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            db_password=SecretStr("unit-only-value-" * 4),
            db_name="evidoc_test_123456abcdef",
        )


def test_development_identity_helper_itself_refuses_unconfirmed_call() -> None:
    import anyio

    settings = Settings(
        _env_file=None,
        db_password=SecretStr("unit-only-value-" * 4),
        auth_origin="http://127.0.0.1",
        auth_allow_http_loopback=True,
    )
    with pytest.raises(ValueError):
        anyio.run(create_identity, settings, "unit@example.com", "unused-test-value")


def test_development_identity_test_scope_requires_exact_recorded_fixture(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import json

    from evidoc.auth import manage

    state = tmp_path / "fixture.json"
    monkeypatch.setattr(manage, "AUTH_TEST_STATE", state)
    settings = Settings(
        _env_file=None,
        environment="test",
        db_name="evidoc_test_123456abcdef",
        db_password=SecretStr("unit-only-value-" * 4),
        auth_origin="http://127.0.0.1:5173",
        auth_allow_http_loopback=True,
    )
    with pytest.raises(ValueError):
        require_local_identity_creation(settings, True)
    state.write_text(json.dumps({"database": "evidoc_test_abcdef123456"}))
    with pytest.raises(ValueError):
        require_local_identity_creation(settings, True)
    state.write_text(json.dumps({"database": settings.db_name}))
    require_local_identity_creation(settings, True)
    with pytest.raises(ValueError):
        require_local_identity_creation(settings, False)
    with pytest.raises(ValueError):
        require_local_identity_creation(
            settings.model_copy(update={"auth_origin": "https://example.com"}), True
        )
