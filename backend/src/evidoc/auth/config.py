"""Explicit trusted browser origin; HTTP is opt-in and loopback-only."""

from dataclasses import dataclass
from urllib.parse import urlsplit

from evidoc.core.config import Settings


@dataclass(frozen=True)
class AuthPolicy:
    origin: str
    allow_http_loopback: bool = False
    session_seconds: int = 3600

    def __post_init__(self) -> None:
        value = urlsplit(self.origin)
        if (
            value.scheme not in {"http", "https"}
            or not value.hostname
            or "@" in value.netloc
            or value.path
            or value.query
            or value.fragment
            or any(character.isspace() for character in self.origin)
            or (
                value.scheme == "http"
                and (
                    not self.allow_http_loopback or value.hostname not in {"127.0.0.1", "localhost"}
                )
            )
        ):
            raise ValueError("Configure an HTTPS origin or explicitly allowed loopback HTTP")
        _ = value.port  # Reject invalid ports at configuration time.

    @classmethod
    def from_settings(cls, settings: Settings) -> "AuthPolicy":
        return cls(settings.auth_origin, settings.auth_allow_http_loopback)

    @property
    def secure(self) -> bool:
        return urlsplit(self.origin).scheme == "https"

    @property
    def session_cookie(self) -> str:
        return "__Host-evidoc_session" if self.secure else "evidoc_session_local"

    @property
    def preauth_cookie(self) -> str:
        return "__Host-evidoc_preauth" if self.secure else "evidoc_preauth_local"
