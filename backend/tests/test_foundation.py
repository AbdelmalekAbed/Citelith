import json
import logging
from collections.abc import Iterator
from unittest.mock import patch

import pytest
from evidoc.core.config import Settings
from evidoc.core.logging import JsonFormatter
from evidoc.main import create_app
from fastapi.testclient import TestClient
from pydantic import SecretStr, ValidationError
from sqlalchemy.exc import OperationalError


@pytest.fixture
def settings() -> Settings:
    return Settings(_env_file=None, db_password=SecretStr("test-only-generated-value-" * 2))


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(settings)) as test_client:
        yield test_client


def test_liveness_does_not_connect_to_database(client: TestClient) -> None:
    with patch(
        "evidoc.api.health.database_ready", side_effect=AssertionError("unexpected DB call")
    ):
        response = client.get("/api/v1/health/live")
    assert response.status_code == 200
    assert response.json() == {"status": "alive"}
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-request-id"]


@pytest.mark.parametrize("available, expected", [(True, 200), (False, 503)])
def test_readiness_states(client: TestClient, available: bool, expected: int) -> None:
    # These are HTTP contract tests, not real database connectivity evidence.
    with (
        patch("evidoc.api.health.database_ready", return_value=available),
        patch("evidoc.api.health.identity_ready", return_value=available),
    ):
        response = client.get("/api/v1/health/ready")
    assert response.status_code == expected
    assert response.json() == {"status": "ready" if available else "not_ready"}


def test_not_found_has_safe_problem_and_correlation(client: TestClient) -> None:
    response = client.get("/missing?password=do-not-echo")
    assert response.status_code == 404
    assert response.headers["content-type"].startswith("application/problem+json")
    assert response.json()["request_id"] == response.headers["x-request-id"]
    assert "do-not-echo" not in response.text


def test_unexpected_error_does_not_disclose_details(client: TestClient) -> None:
    with patch("evidoc.api.health.database_ready", side_effect=RuntimeError("private DSN")):
        response = client.get("/api/v1/health/ready")
    assert response.status_code == 500
    assert "private DSN" not in response.text


def test_openapi_limits_scope_to_health_and_minimal_auth(client: TestClient) -> None:
    schema = client.get("/api/openapi.json").json()
    assert set(schema["paths"]) == {
        "/api/v1/health/live",
        "/api/v1/health/ready",
        "/api/v1/auth/csrf",
        "/api/v1/auth/login",
        "/api/v1/auth/me",
        "/api/v1/auth/logout",
        "/api/v1/workspaces/{workspace_id}/search",
        "/api/v1/workspaces/{workspace_id}/documents/{document_id}/versions/{version_id}/index",
        "/api/v1/workspaces/{workspace_id}/documents/{document_id}/versions/{version_id}/embeddings",
        "/api/v1/workspaces/{workspace_id}/documents/{document_id}/versions/{version_id}/embeddings/retry",
        "/api/v1/workspaces/{workspace_id}/documents/{document_id}/versions/{version_id}/embeddings/cancel",
        "/api/v1/workspaces",
        "/api/v1/workspaces/{workspace_id}",
        "/api/v1/workspaces/{workspace_id}/documents/{document_id}/versions/{version_id}/extraction",
        "/api/v1/workspaces/{workspace_id}/documents/{document_id}/versions/{version_id}/extraction/preview",
        "/api/v1/workspaces/{workspace_id}/documents",
        "/api/v1/workspaces/{workspace_id}/documents/{document_id}",
        "/api/v1/workspaces/{workspace_id}/documents/{document_id}/versions/{version_id}/source",
    }


def test_config_rejects_privileged_identity_and_real_inference() -> None:
    for field, value in [("db_user", "postgres"), ("inference_mode", "hosted")]:
        with pytest.raises(ValidationError):
            Settings.model_validate({"db_password": "x" * 48, field: value})


def test_placeholder_password_is_rejected_without_echo() -> None:
    with pytest.raises(ValidationError) as error:
        Settings(_env_file=None, db_password=SecretStr("REPLACE_WITH_GENERATED_LOCAL_SECRET"))
    assert "REPLACE_WITH" not in str(error.value)


def test_database_errors_fail_readiness_closed(settings: Settings) -> None:
    from evidoc.persistence.database import create_database_engine, database_ready

    engine = create_database_engine(settings)
    try:
        with patch.object(
            engine, "connect", side_effect=OperationalError("secret", {}, Exception())
        ):
            assert database_ready(engine) is False
    finally:
        engine.dispose()


def test_log_formatter_omits_unapproved_fields() -> None:
    record = logging.LogRecord("evidoc", logging.ERROR, "", 0, "safe_event", (), None)
    record.__dict__.update({"password": "do-not-log", "request_id": "test-id"})
    rendered = JsonFormatter().format(record)
    assert "do-not-log" not in rendered
    assert json.loads(rendered)["request_id"] == "test-id"
