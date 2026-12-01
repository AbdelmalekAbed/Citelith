"""Browser cookie recovery uses the actual app, restricted identities and PostgreSQL."""

import pytest
from evidoc.auth.service import AuthResources
from httpx2 import AsyncClient

from .support import Harness, bootstrap, login

pytestmark = [pytest.mark.anyio, pytest.mark.integration, pytest.mark.auth_integration]


@pytest.mark.parametrize("endpoint", ["csrf", "me", "logout"])
async def test_invalid_http_only_cookie_is_expired_for_browser_recovery(
    endpoint: str, harness: Harness, live: tuple[AsyncClient, AuthResources]
) -> None:
    client, auth = live
    await login(client, harness)
    harness.sql("UPDATE identity.auth_sessions SET revoked_at=statement_timestamp()")
    headers = {"Origin": "https://testserver"}
    if endpoint == "logout":
        response = await client.post("/api/v1/auth/logout", headers=headers)
    else:
        response = await client.get("/api/v1/auth/" + endpoint, headers=headers)
    assert response.status_code == 401 and response.json()["code"] == "auth_failure"
    cookie = response.headers["set-cookie"]
    assert all(flag in cookie for flag in ("Max-Age=0", "HttpOnly", "Secure", "SameSite=lax"))
    assert auth.policy.session_cookie not in client.cookies
    assert len(await bootstrap(client)) == 43
    await login(client, harness)
    assert (await client.get("/api/v1/auth/me")).status_code == 200
