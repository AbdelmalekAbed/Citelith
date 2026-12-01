"""Actual ASGI handlers, Argon2 and PostgreSQL. No authentication/database mocks."""

import logging
import secrets
from http.cookies import SimpleCookie
from uuid import UUID

import anyio
import pytest
from evidoc_auth_spike.app import Profile, create_app
from evidoc_auth_spike.security import PASSWORD_HELPER, Resources, digest
from httpx2 import ASGITransport, AsyncClient
from sqlalchemy import text
from support import Harness, bootstrap, login

pytestmark = [pytest.mark.anyio, pytest.mark.security]


async def test_login_password_digest_storage_and_rotation(
    harness: Harness, live: tuple[AsyncClient, Resources], caplog: pytest.LogCaptureFixture
) -> None:
    client, resources = live
    caplog.set_level(logging.INFO, logger="evidoc.auth_spike")
    csrf = await bootstrap(client)
    handle = client.cookies[Profile().preauth_cookie]
    response = await client.post(
        "/spike/auth/login",
        data={
            "username": "seed@example.com",
            "password": harness.password,
        },
        headers={"Origin": Profile().origin, "X-CSRF-Token": csrf},
    )
    assert response.status_code == 204
    raw = client.cookies[Profile().session_cookie]
    ok = raw != handle and raw != csrf and len(raw) == 43
    assert ok
    with harness.identity.connect() as c:
        row = (
            c.execute(text(f"SELECT * FROM {harness.fixture.schema_name}.sessions"))
            .mappings()
            .one()
        )
        password_hash = c.execute(
            text(f"SELECT hashed_password FROM {harness.fixture.schema_name}.users")
        ).scalar_one()
        ok = row["token_hash"] == digest(raw) and raw not in str(row) and csrf not in str(row)
        assert ok
        preauth = (
            c.execute(text(f"SELECT * FROM {harness.fixture.schema_name}.preauth")).mappings().one()
        )
        ok = preauth["handle_hash"] == digest(handle) and all(
            value not in str(preauth) for value in (handle, csrf, harness.password)
        )
        assert ok
        assert str(password_hash).startswith("$argon2id$v=19$m=65536,t=3,p=1$")
        assert PASSWORD_HELPER.verify_and_update(harness.password, str(password_hash))[0]
    me = await client.get("/spike/auth/me")
    assert me.status_code == 200
    assert UUID(me.json()["user_id"]) == harness.user_id
    assert me.headers["cache-control"] == "no-store"
    assert resources.checked_out() == (0, 0)
    ok = all(value not in caplog.text for value in (raw, csrf, handle, harness.password))
    assert ok
    # Possession of a stored digest is not possession of the cookie credential.
    client.cookies.clear()
    client.cookies.set(Profile().session_cookie, digest(raw))
    assert (await client.get("/spike/auth/me")).status_code == 401


@pytest.mark.parametrize("kind", ["wrong", "missing-user", "inactive", "bad-hash"])
async def test_invalid_credentials_safe_failures(
    kind: str, harness: Harness, live: tuple[AsyncClient, Resources]
) -> None:
    client, _ = live
    if kind == "inactive":
        harness.sql("UPDATE {schema}.users SET is_active=false")
    if kind == "bad-hash":
        harness.sql("UPDATE {schema}.users SET hashed_password='invalid-hash'")
    token = await bootstrap(client)
    response = await client.post(
        "/spike/auth/login",
        data={
            "username": "absent@example.com" if kind == "missing-user" else "seed@example.com",
            "password": "invalid-test-credential" if kind == "wrong" else harness.password,
        },
        headers={"Origin": Profile().origin, "X-CSRF-Token": token},
    )
    assert response.status_code == 401
    assert response.json() == {"detail": "request rejected"}
    assert Profile().session_cookie not in client.cookies
    with harness.identity.connect() as c:
        assert (
            c.execute(
                text(f"SELECT count(*) FROM {harness.fixture.schema_name}.sessions")
            ).scalar_one()
            == 0
        )


@pytest.mark.parametrize("state", ["expired", "revoked", "deactivated"])
async def test_session_invalidation(
    state: str, harness: Harness, live: tuple[AsyncClient, Resources]
) -> None:
    client, resources = live
    await login(client, harness)
    actor = await resources.actor(client.cookies[Profile().session_cookie])
    if state == "expired":
        harness.sql(
            "UPDATE {schema}.sessions SET expires_at=statement_timestamp()-interval '1 second'"
        )
    elif state == "revoked":
        harness.sql("UPDATE {schema}.sessions SET revoked=true")
    else:
        harness.sql("UPDATE {schema}.users SET is_active=false")
    assert (await client.get("/spike/auth/me")).status_code == 401
    with pytest.raises(PermissionError):
        await anyio.to_thread.run_sync(resources.protected, actor)


@pytest.mark.parametrize("secure", [True, False])
async def test_cookie_profiles_and_logout(secure: bool, harness: Harness) -> None:
    profile = Profile() if secure else Profile(origin="http://127.0.0.1")
    resources = Resources(harness.fixture)
    app = create_app(resources, profile)
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url=profile.origin) as client,
    ):
        response = await client.get("/spike/auth/csrf")
        pre_cookie: SimpleCookie = SimpleCookie()
        pre_cookie.load(response.headers["set-cookie"])
        pre = pre_cookie[profile.preauth_cookie]
        assert bool(pre["secure"]) == secure and pre["httponly"]
        csrf = response.json()["csrf_token"]
        response = await client.post(
            "/spike/auth/login",
            data={
                "username": "seed@example.com",
                "password": harness.password,
            },
            headers={"Origin": profile.origin, "X-CSRF-Token": csrf},
        )
        assert response.status_code == 204
        cookies: SimpleCookie = SimpleCookie()
        for value in response.headers.get_list("set-cookie"):
            cookies.load(value)
        session = cookies[profile.session_cookie]
        assert session["httponly"] and bool(session["secure"]) == secure
        assert session["samesite"] == "lax" and session["path"] == "/"
        assert not session["domain"] and int(session["max-age"]) == profile.session_seconds
        assert int(cookies[profile.preauth_cookie]["max-age"]) == 0
        csrf = await bootstrap(client)
        raw = client.cookies[profile.session_cookie]
        response = await client.post(
            "/spike/auth/logout",
            headers={
                "Origin": profile.origin,
                "X-CSRF-Token": csrf,
            },
        )
        assert response.status_code == 204
        assert "Max-Age=0" in response.headers["set-cookie"]
        client.cookies.set(profile.session_cookie, raw)
        assert (await client.get("/spike/auth/me")).status_code == 401


@pytest.mark.parametrize(
    "fault", ["missing", "mismatch", "expired", "foreign", "no-source", "null"]
)
async def test_prelogin_csrf_rejects(
    fault: str, harness: Harness, live: tuple[AsyncClient, Resources]
) -> None:
    client, _ = live
    csrf = await bootstrap(client)
    headers = {"Origin": Profile().origin, "X-CSRF-Token": csrf}
    if fault == "missing":
        headers.pop("X-CSRF-Token")
    elif fault == "mismatch":
        headers["X-CSRF-Token"] = secrets.token_urlsafe(32)
    elif fault == "expired":
        harness.sql(
            "UPDATE {schema}.preauth SET expires_at=statement_timestamp()-interval '1 second'"
        )
    elif fault == "foreign":
        headers["Origin"] = "https://spike.example.attacker.invalid"
    elif fault == "no-source":
        headers.pop("Origin")
    else:
        headers["Origin"] = "null"
    response = await client.post(
        "/spike/auth/login",
        data={
            "username": "seed@example.com",
            "password": harness.password,
        },
        headers=headers,
    )
    assert response.status_code == 403


async def test_preauth_binding_replay_and_fresh_login_tokens(
    harness: Harness, live: tuple[AsyncClient, Resources]
) -> None:
    client, _ = live
    csrf = await bootstrap(client)
    original = client.cookies[Profile().preauth_cookie]
    # A valid token presented with a different anonymous cookie cannot authenticate.
    client.cookies.clear()
    client.cookies.set(Profile().preauth_cookie, secrets.token_urlsafe(32))
    response = await client.post(
        "/spike/auth/login",
        data={
            "username": "seed@example.com",
            "password": harness.password,
        },
        headers={"Origin": Profile().origin, "X-CSRF-Token": csrf},
    )
    assert response.status_code == 403
    client.cookies.clear()
    client.cookies.set(Profile().preauth_cookie, original)
    response = await client.post(
        "/spike/auth/login",
        data={
            "username": "seed@example.com",
            "password": harness.password,
        },
        headers={"Origin": Profile().origin, "X-CSRF-Token": csrf},
    )
    assert response.status_code == 204
    first = client.cookies[Profile().session_cookie]
    client.cookies.clear()
    client.cookies.set(Profile().preauth_cookie, original)
    response = await client.post(
        "/spike/auth/login",
        data={
            "username": "seed@example.com",
            "password": harness.password,
        },
        headers={"Origin": Profile().origin, "X-CSRF-Token": csrf},
    )
    assert response.status_code == 403
    client.cookies.clear()
    await login(client, harness)
    ok = client.cookies[Profile().session_cookie] != first
    assert ok


@pytest.mark.parametrize("endpoint", ["/spike/mutation", "/spike/auth/logout"])
@pytest.mark.parametrize("fault", ["missing", "invalid", "preauth", "foreign"])
async def test_authenticated_csrf_and_logout(
    endpoint: str, fault: str, harness: Harness, live: tuple[AsyncClient, Resources]
) -> None:
    client, _ = live
    prior = await bootstrap(client)
    # login() reuses/rotates the anonymous record, then rotates to session-bound CSRF.
    csrf = await login(client, harness)
    headers = {"Origin": Profile().origin, "X-CSRF-Token": csrf}
    if fault == "missing":
        headers.pop("X-CSRF-Token")
    elif fault == "invalid":
        headers["X-CSRF-Token"] = "malformed"
    elif fault == "preauth":
        headers["X-CSRF-Token"] = prior
    else:
        headers["Origin"] = "https://foreign.invalid"
    assert (await client.post(endpoint, headers=headers)).status_code == 403
    assert (await client.get("/spike/auth/me")).status_code == 200


async def test_referer_and_real_mutation(
    harness: Harness, live: tuple[AsyncClient, Resources]
) -> None:
    client, _ = live
    csrf = await login(client, harness)
    response = await client.post(
        "/spike/mutation",
        headers={
            "Referer": Profile().origin + "/form",
            "X-CSRF-Token": csrf,
        },
    )
    assert response.status_code == 200 and response.json() == {"counter": 1}
    assert (
        await client.post(
            "/spike/mutation",
            headers={
                "Referer": Profile().origin + ".attacker.invalid/",
                "X-CSRF-Token": csrf,
            },
        )
    ).status_code == 403
    assert (
        await client.get("/spike/auth/csrf", headers={"Origin": "https://foreign.invalid"})
    ).status_code == 403


@pytest.mark.parametrize("raw", ["", "a", "f" * 64, "x" * 5000, "invalid!" * 7])
async def test_malformed_session_tokens(raw: str, live: tuple[AsyncClient, Resources]) -> None:
    client, resources = live
    client.cookies.set(Profile().session_cookie, raw)
    response = await client.get("/spike/auth/me")
    assert response.status_code == 401 and response.json() == {"detail": "request rejected"}
    assert resources.checked_out() == (0, 0)


async def test_missing_and_malformed_preauth_cookie(
    harness: Harness, live: tuple[AsyncClient, Resources]
) -> None:
    client, _ = live
    csrf = await bootstrap(client)
    client.cookies.clear()
    for value in (None, "malformed!"):
        if value is not None:
            client.cookies.set(Profile().preauth_cookie, value)
        response = await client.post(
            "/spike/auth/login",
            data={
                "username": "seed@example.com",
                "password": harness.password,
            },
            headers={"Origin": Profile().origin, "X-CSRF-Token": csrf},
        )
        assert response.status_code == 403
