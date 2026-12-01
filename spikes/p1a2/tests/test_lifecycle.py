"""Credential transitions and negative security boundaries over real PostgreSQL."""

import logging
import secrets

import anyio
import pytest
from evidoc_auth_spike.app import Profile, create_app
from evidoc_auth_spike.models import User
from evidoc_auth_spike.security import PASSWORD_HELPER, HashedStrategy, Resources
from httpx2 import ASGITransport, AsyncClient
from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher
from sqlalchemy import text
from support import Harness, bootstrap, login

pytestmark = [pytest.mark.anyio, pytest.mark.security]


@pytest.mark.parametrize("change", ["disable-reactivate", "password"])
async def test_credential_changes_revoke_old_sessions_permanently(
    change: str, harness: Harness, live: tuple[AsyncClient, Resources]
) -> None:
    client, _ = live
    await login(client, harness)
    old = client.cookies[Profile().session_cookie]
    if change == "disable-reactivate":
        harness.sql("UPDATE {schema}.users SET is_active=false")
        harness.sql("UPDATE {schema}.users SET is_active=true")
    else:
        harness.password = secrets.token_urlsafe(32)
        new_hash = await anyio.to_thread.run_sync(PASSWORD_HELPER.hash, harness.password)
        with harness.identity.begin() as c:
            c.execute(
                text(f"UPDATE {harness.fixture.schema_name}.users SET hashed_password=:hash"),
                {"hash": new_hash},
            )
    assert (await client.get("/spike/auth/me")).status_code == 401
    client.cookies.clear()
    await login(client, harness)
    new = client.cookies[Profile().session_cookie]
    ok = new != old
    assert ok
    client.cookies.clear()
    client.cookies.set(Profile().session_cookie, old)
    assert (await client.get("/spike/auth/me")).status_code == 401


async def test_adapter_password_upgrade_cannot_commit_or_replay_preauth(
    harness: Harness, live: tuple[AsyncClient, Resources]
) -> None:
    client, _ = live
    weak = PasswordHash((Argon2Hasher(time_cost=2, memory_cost=19456, parallelism=1),))
    old_hash = await anyio.to_thread.run_sync(weak.hash, harness.password)
    with harness.identity.begin() as c:
        c.execute(
            text(f"UPDATE {harness.fixture.schema_name}.users SET hashed_password=:hash"),
            {"hash": old_hash},
        )
    csrf = await bootstrap(client)
    handle = client.cookies[Profile().preauth_cookie]
    # CSRF rejection happens before the credential helper can upgrade anything.
    response = await client.post(
        "/spike/auth/login",
        data={
            "username": "seed@example.com",
            "password": harness.password,
        },
        headers={"Origin": Profile().origin, "X-CSRF-Token": "invalid"},
    )
    assert response.status_code == 403
    with harness.identity.connect() as c:
        stored = c.execute(
            text(f"SELECT hashed_password FROM {harness.fixture.schema_name}.users")
        ).scalar_one()
        unchanged = stored == old_hash
        assert unchanged
    response = await client.post(
        "/spike/auth/login",
        data={
            "username": "seed@example.com",
            "password": harness.password,
        },
        headers={"Origin": Profile().origin, "X-CSRF-Token": csrf},
    )
    assert response.status_code == 204
    with harness.identity.connect() as c:
        assert str(
            c.execute(
                text(f"SELECT hashed_password FROM {harness.fixture.schema_name}.users")
            ).scalar_one()
        ).startswith("$argon2id$v=19$m=65536,t=3,p=1$")
        assert (
            c.execute(
                text(f"SELECT consumed FROM {harness.fixture.schema_name}.preauth")
            ).scalar_one()
            is True
        )
        assert (
            c.execute(
                text(
                    f"SELECT count(*) FROM {harness.fixture.schema_name}.sessions WHERE NOT revoked"
                )
            ).scalar_one()
            == 1
        )
    client.cookies.clear()
    client.cookies.set(Profile().preauth_cookie, handle)
    assert (
        await client.post(
            "/spike/auth/login",
            data={
                "username": "seed@example.com",
                "password": harness.password,
            },
            headers={"Origin": Profile().origin, "X-CSRF-Token": csrf},
        )
    ).status_code == 403


async def test_csrf_is_bound_to_session_and_rotates(
    harness: Harness, live: tuple[AsyncClient, Resources]
) -> None:
    client, resources = live
    first = await login(client, harness)
    second = await bootstrap(client)
    assert (
        await client.post(
            "/spike/mutation",
            headers={
                "Origin": Profile().origin,
                "X-CSRF-Token": first,
            },
        )
    ).status_code == 403
    assert (
        await client.post(
            "/spike/mutation",
            headers={
                "Origin": Profile().origin,
                "X-CSRF-Token": second,
            },
        )
    ).status_code == 200
    # Independent browser-cookie jar, same app and same user, distinct session.
    async with AsyncClient(
        transport=ASGITransport(app=create_app(resources)), base_url=Profile().origin
    ) as other:
        await login(other, harness)
        assert (
            await other.post(
                "/spike/mutation",
                headers={
                    "Origin": Profile().origin,
                    "X-CSRF-Token": second,
                },
            )
        ).status_code == 403


@pytest.mark.parametrize("source", ["malformed", "precedence", "userinfo", "none"])
async def test_source_header_strictness(
    source: str, harness: Harness, live: tuple[AsyncClient, Resources]
) -> None:
    client, _ = live
    csrf = await login(client, harness)
    headers = {"X-CSRF-Token": csrf}
    if source == "malformed":
        headers["Referer"] = "https://["
    elif source == "precedence":
        headers |= {"Origin": "https://foreign.invalid", "Referer": Profile().origin + "/"}
    elif source == "userinfo":
        headers["Referer"] = "https://untrusted@spike.example/"
    assert (await client.post("/spike/mutation", headers=headers)).status_code == 403


async def test_input_and_origin_boundaries(live: tuple[AsyncClient, Resources]) -> None:
    client, _ = live
    assert (
        await client.get("/spike/auth/csrf", headers={"Host": "foreign.invalid"})
    ).status_code == 400
    assert (await client.get("/spike/auth/csrf?unexpected=value")).status_code == 400
    assert (await client.post("/spike/auth/login", content="x" * 4097)).status_code == 413
    assert (
        await client.get("/spike/auth/csrf", headers={"Sec-Fetch-Site": "cross-site"})
    ).status_code == 403
    for _ in range(30):
        assert (await client.get("/spike/auth/csrf")).status_code == 200
    assert (await client.get("/spike/auth/csrf")).status_code == 429
    with pytest.raises(ValueError):
        Profile(origin="http://external.invalid")
    assert Profile(origin="HTTPS://spike.example").secure


async def test_database_error_is_generic_and_rolls_back(
    harness: Harness,
    live: tuple[AsyncClient, Resources],
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    client, resources = live
    csrf = await bootstrap(client)

    async def fail(strategy: HashedStrategy, _user: User) -> str:
        # Deliberate failure injection only. PostgreSQL itself executes/errors.
        await strategy.db.execute(text("SELECT 1/0"))
        raise AssertionError("PostgreSQL should reject division by zero")

    monkeypatch.setattr(HashedStrategy, "write_token", fail)
    caplog.set_level(logging.INFO, logger="evidoc.auth_spike")
    response = await client.post(
        "/spike/auth/login",
        data={
            "username": "seed@example.com",
            "password": harness.password,
        },
        headers={"Origin": Profile().origin, "X-CSRF-Token": csrf},
    )
    assert response.status_code == 500 and response.json() == {"detail": "request rejected"}
    assert Profile().session_cookie not in client.cookies
    assert resources.checked_out() == (0, 0)
    with harness.identity.connect() as c:
        assert (
            c.execute(
                text(f"SELECT consumed FROM {harness.fixture.schema_name}.preauth")
            ).scalar_one()
            is False
        )
        assert (
            c.execute(
                text(f"SELECT count(*) FROM {harness.fixture.schema_name}.sessions")
            ).scalar_one()
            == 0
        )
    ok = all(value not in caplog.text for value in (csrf, harness.password, "1/0"))
    assert ok
