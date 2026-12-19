"""Creator authentication with declared assurance levels.

Production requirement (Documents 1, 3, 6): creator approvals and the emergency
stop use FIDO2 hardware security keys, two of them, one spare kept apart.
Purchase postponed by the creator (17 Dec 2026). The design keeps one
interface so stronger methods plug in later without changing callers:

  dev-token         random token in a 0600 file. DEVELOPMENT ONLY.
  platform-passkey  WebAuthn passkey protected by the Mac's Secure Enclave / Touch ID.
                    Free on the creator's Mac; a step up, still not the production level
                    (one device, may be synced by the platform).
  hardware-key      FIDO2 roaming security key. PRODUCTION LEVEL.

Every authentication result carries its level; ``production_ready`` is true only
at the production level. Only dev-token is implemented in the prototype.
"""

from __future__ import annotations

import hmac
from dataclasses import dataclass

LEVELS = ("dev-token", "platform-passkey", "hardware-key")
PRODUCTION_LEVEL = "hardware-key"


@dataclass(frozen=True)
class AuthResult:
    principal: str
    method: str
    level: str

    @property
    def production_ready(self) -> bool:
        return LEVELS.index(self.level) >= LEVELS.index(PRODUCTION_LEVEL)

    def to_dict(self) -> dict:
        return {"principal": self.principal, "method": self.method, "level": self.level,
                "production_ready": self.production_ready}


class Authenticator:
    level = "dev-token"
    method = "abstract"

    def verify(self, headers) -> AuthResult | None:   # pragma: no cover - interface
        raise NotImplementedError


class DevTokenAuthenticator(Authenticator):
    """X-Creator-Token header compared in constant time. Development substitute."""
    level = "dev-token"
    method = "local-token"

    def __init__(self, token: str):
        if len(token) < 32:
            raise ValueError("creator token too short")
        self._token = token.encode()

    def verify(self, headers) -> AuthResult | None:
        given = (headers.get("X-Creator-Token") or "").encode()
        if given and hmac.compare_digest(given, self._token):
            return AuthResult("creator", self.method, self.level)
        return None

    def describe(self) -> dict:
        return {"method": self.method, "level": self.level, "production_level": PRODUCTION_LEVEL,
                "production_ready": False,
                "upgrade_path": list(LEVELS)}
