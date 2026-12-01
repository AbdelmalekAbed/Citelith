"""New actual-application tests; case patterns adapted from the approved experiment."""

import logging
import secrets
from http.cookies import SimpleCookie
from typing import cast

import anyio
import pytest
from evidoc.auth.credentials import PASSWORD_HELPER
from evidoc.auth.errors import AuthFailure
from evidoc.auth.service import AuthResources
from evidoc.auth.tokens import digest
from evidoc.main import create_app
from httpx2 import ASGITransport, AsyncClient
from sqlalchemy import text

from .support import ORIGIN, Harness, bootstrap, login

pytestmark = [pytest.mark.anyio, pytest.mark.integration, pytest.mark.auth_integration]


async def test_integrated_login_storage_identity_and_log_secrecy(
    harness: Harness, live: tuple[AsyncClient, AuthResources], caplog: pytest.LogCaptureFixture
) -> None:
    client, auth = live
    caplog.set_level(logging.INFO, logger="evidoc")
    csrf = await bootstrap(client)
    handle = client.cookies[auth.policy.preauth_cookie]
    response = await client.post(
        "/api/v1/auth/login",
        data={
            "username": "seed@example.com",
            "password": harness.password,
        },
        headers={"Origin": ORIGIN, "X-CSRF-Token": csrf},
    )
    assert response.status_code == 204 and not response.content
    raw = client.cookies[auth.policy.session_cookie]
    assert len(raw) == 43
    ok = raw != csrf and raw != handle
    assert ok
    with harness.identity.connect() as c:
        session = c.execute(text("SELECT * FROM identity.auth_sessions")).mappings().one()
        anonymous = c.execute(text("SELECT * FROM identity.preauth_sessions")).mappings().one()
        hashed = c.execute(text("SELECT hashed_password FROM identity.users")).scalar_one()
        ok = session["token_hash"] == digest(raw) and anonymous["handle_hash"] == digest(handle)
        assert ok
        ok = all(
            value not in str(session) + str(anonymous) + str(hashed)
            for value in (raw, csrf, handle, harness.password)
        )
        assert ok
        assert str(hashed).startswith("$argon2id$v=19$m=65536,t=3,p=1$")
        assert PASSWORD_HELPER.verify_and_update(harness.password, str(hashed))[0]
    response = await client.get("/api/v1/auth/me")
    assert response.status_code == 200 and response.json() == {"id": str(harness.user_id)}
    assert response.headers["cache-control"] == "no-store"
    ok = all(value not in caplog.text for value in (raw, csrf, handle, harness.password))
    assert ok
    client.cookies.clear()
    client.cookies.set(auth.policy.session_cookie, digest(raw))
    assert (await client.get("/api/v1/auth/me")).status_code == 401


@pytest.mark.parametrize("kind", ["wrong", "unknown", "inactive", "malformed-hash"])
async def test_integrated_credential_rejections(
    kind: str, harness: Harness, live: tuple[AsyncClient, AuthResources]
) -> None:
    client, auth = live
    if kind == "inactive":
        harness.sql("UPDATE identity.users SET is_active=false")
    elif kind == "malformed-hash":
        harness.sql("UPDATE identity.users SET hashed_password='invalid'")
    csrf = await bootstrap(client)
    response = await client.post(
        "/api/v1/auth/login",
        data={
            "username": "absent@example.com" if kind == "unknown" else "seed@example.com",
            "password": "incorrect-credential" if kind == "wrong" else harness.password,
        },
        headers={"Origin": ORIGIN, "X-CSRF-Token": csrf},
    )
    assert response.status_code == 401 and response.json()["code"] == "auth_failure"
    assert auth.policy.session_cookie not in client.cookies
    with harness.identity.connect() as c:
        assert c.execute(text("SELECT count(*) FROM identity.auth_sessions")).scalar_one() == 0


@pytest.mark.parametrize("state", ["expired", "revoked", "disable-reactivate", "password-change"])
async def test_integrated_invalidation_and_sync_recheck(
    state: str, harness: Harness, live: tuple[AsyncClient, AuthResources]
) -> None:
    client, auth = live
    await login(client, harness)
    actor = await auth.actor(client.cookies[auth.policy.session_cookie])
    if state == "expired":
        harness.sql(
            "UPDATE identity.auth_sessions SET expires_at=statement_timestamp()-interval '1 second'"
        )
    elif state == "revoked":
        harness.sql("UPDATE identity.auth_sessions SET revoked_at=statement_timestamp()")
    elif state == "disable-reactivate":
        harness.sql("UPDATE identity.users SET is_active=false")
        harness.sql("UPDATE identity.users SET is_active=true")
    else:
        replacement = await anyio.to_thread.run_sync(
            PASSWORD_HELPER.hash, secrets.token_urlsafe(32)
        )
        with harness.identity.begin() as c:
            c.execute(
                text("UPDATE identity.users SET hashed_password=:hash"), {"hash": replacement}
            )
    assert (await client.get("/api/v1/auth/me")).status_code == 401
    with pytest.raises(AuthFailure):
        await anyio.to_thread.run_sync(harness.protected, auth.business, actor)


@pytest.mark.parametrize("secure", [True, False])
async def test_integrated_cookie_modes_and_logout(secure: bool, harness: Harness) -> None:
    origin = ORIGIN if secure else "http://127.0.0.1"
    settings = harness.settings.model_copy(
        update={"auth_origin": origin, "auth_allow_http_loopback": not secure}
    )
    app = create_app(settings)
    async with app.router.lifespan_context(app):
        auth = cast(AuthResources, app.state.auth)
        async with AsyncClient(transport=ASGITransport(app=app), base_url=origin) as client:
            response = await client.get("/api/v1/auth/csrf")
            csrf = response.json()["csrf_token"]
            pre: SimpleCookie = SimpleCookie()
            pre.load(response.headers["set-cookie"])
            assert pre[auth.policy.preauth_cookie]["httponly"]
            assert bool(pre[auth.policy.preauth_cookie]["secure"]) == secure
            response = await client.post(
                "/api/v1/auth/login",
                data={
                    "username": "seed@example.com",
                    "password": harness.password,
                },
                headers={"Origin": origin, "X-CSRF-Token": csrf},
            )
            assert response.status_code == 204
            cookie: SimpleCookie = SimpleCookie()
            for value in response.headers.get_list("set-cookie"):
                cookie.load(value)
            session = cookie[auth.policy.session_cookie]
            assert session["httponly"] and bool(session["secure"]) == secure
            assert session["samesite"] == "lax" and session["path"] == "/" and not session["domain"]
            assert int(session["max-age"]) == auth.policy.session_seconds
            csrf = await bootstrap(client)
            raw = client.cookies[auth.policy.session_cookie]
            response = await client.post(
                "/api/v1/auth/logout", headers={"Origin": origin, "X-CSRF-Token": csrf}
            )
            assert response.status_code == 204 and "Max-Age=0" in response.headers["set-cookie"]
            client.cookies.set(auth.policy.session_cookie, raw)
            assert (await client.get("/api/v1/auth/me")).status_code == 401


@pytest.mark.parametrize(
    "fault",
    [
        "missing-token",
        "mismatch",
        "expired",
        "missing-cookie",
        "malformed-cookie",
        "foreign",
        "null",
        "no-source",
    ],
)
async def test_integrated_prelogin_csrf(
    fault: str, harness: Harness, live: tuple[AsyncClient, AuthResources]
) -> None:
    client, auth = live
    csrf = await bootstrap(client)
    headers = {"Origin": ORIGIN, "X-CSRF-Token": csrf}
    if fault == "missing-token":
        headers.pop("X-CSRF-Token")
    elif fault == "mismatch":
        headers["X-CSRF-Token"] = secrets.token_urlsafe(32)
    elif fault == "expired":
        harness.sql(
            "UPDATE identity.preauth_sessions SET "
            "expires_at=statement_timestamp()-interval '1 second'"
        )
    elif fault in {"missing-cookie", "malformed-cookie"}:
        client.cookies.clear()
        if fault == "malformed-cookie":
            client.cookies.set(auth.policy.preauth_cookie, "malformed!")
    elif fault == "foreign":
        headers["Origin"] = ORIGIN + ".attacker.invalid"
    elif fault == "null":
        headers["Origin"] = "null"
    else:
        headers.pop("Origin")
    response = await client.post(
        "/api/v1/auth/login",
        data={
            "username": "seed@example.com",
            "password": harness.password,
        },
        headers=headers,
    )
    assert response.status_code == 403


@pytest.mark.parametrize(
    "fault", ["missing", "invalid", "preauth", "foreign", "no-source", "precedence", "bad-referer"]
)
async def test_integrated_authenticated_csrf_logout(
    fault: str, harness: Harness, live: tuple[AsyncClient, AuthResources]
) -> None:
    client, _ = live
    prior = await bootstrap(client)
    csrf = await login(client, harness)
    headers = {"Origin": ORIGIN, "X-CSRF-Token": csrf}
    if fault == "missing":
        headers.pop("X-CSRF-Token")
    elif fault == "invalid":
        headers["X-CSRF-Token"] = "invalid"
    elif fault == "preauth":
        headers["X-CSRF-Token"] = prior
    elif fault == "foreign":
        headers["Origin"] = "https://foreign.invalid"
    elif fault == "no-source":
        headers.pop("Origin")
    elif fault == "precedence":
        headers |= {"Origin": "https://foreign.invalid", "Referer": ORIGIN + "/"}
    else:
        headers.pop("Origin")
        headers["Referer"] = "https://["
    assert (await client.post("/api/v1/auth/logout", headers=headers)).status_code == 403
    assert (await client.get("/api/v1/auth/me")).status_code == 200


@pytest.mark.parametrize("raw", ["", "a", "f" * 64, "x" * 5000, "invalid!"])
async def test_integrated_malformed_sessions(
    raw: str, live: tuple[AsyncClient, AuthResources]
) -> None:
    client, auth = live
    client.cookies.set(auth.policy.session_cookie, raw)
    response = await client.get("/api/v1/auth/me")
    assert response.status_code == 401 and response.json()["code"] == "auth_failure"
    assert auth.checked_out() == (0, 0)


async def test_integrated_binding_rotation_replay_and_referer(
    harness: Harness, live: tuple[AsyncClient, AuthResources]
) -> None:
    client, auth = live
    csrf = await bootstrap(client)
    pre = client.cookies[auth.policy.preauth_cookie]
    client.cookies.clear()
    client.cookies.set(auth.policy.preauth_cookie, secrets.token_urlsafe(32))
    assert (
        await client.post(
            "/api/v1/auth/login",
            data={"username": "seed@example.com", "password": harness.password},
            headers={"Origin": ORIGIN, "X-CSRF-Token": csrf},
        )
    ).status_code == 403
    client.cookies.clear()
    client.cookies.set(auth.policy.preauth_cookie, pre)
    assert (
        await client.post(
            "/api/v1/auth/login",
            data={"username": "seed@example.com", "password": harness.password},
            headers={"Referer": ORIGIN + "/form", "X-CSRF-Token": csrf},
        )
    ).status_code == 204
    first = client.cookies[auth.policy.session_cookie]
    client.cookies.clear()
    client.cookies.set(auth.policy.preauth_cookie, pre)
    assert (
        await client.post(
            "/api/v1/auth/login",
            data={"username": "seed@example.com", "password": harness.password},
            headers={"Origin": ORIGIN, "X-CSRF-Token": csrf},
        )
    ).status_code == 403
    client.cookies.clear()
    old = await login(client, harness)
    ok = client.cookies[auth.policy.session_cookie] != first
    assert ok
    new = await bootstrap(client)
    assert (
        await client.post("/api/v1/auth/logout", headers={"Origin": ORIGIN, "X-CSRF-Token": old})
    ).status_code == 403
    assert (
        await client.post(
            "/api/v1/auth/logout", headers={"Referer": ORIGIN + "/form", "X-CSRF-Token": new}
        )
    ).status_code == 204
