"""Authentication, 2FA TOTP, and session bootstrap helpers."""
from __future__ import annotations

import base64
import hashlib
import hmac
import struct
import time

from ..errors import AuthError
from ..session import SessionStorage


class AuthModule:
    """Login, 2FA TOTP generation, session token minting, and logout."""

    def __init__(self, client):
        self._client = client

    @staticmethod
    def totp_code(secret_base32: str, *, timestamp: int | None = None, step: int = 30) -> str:
        """Generate a 6-digit RFC 6238 TOTP code from a base32 2FA seed."""
        cleaned = secret_base32.replace(" ", "").strip().upper()
        pad = "=" * (-len(cleaned) % 8)
        key = base64.b32decode(cleaned + pad)
        counter = int((time.time() if timestamp is None else timestamp) // step)
        digest = hmac.new(key, struct.pack(">Q", counter), hashlib.sha1).digest()
        offset = digest[-1] & 0x0F
        code_int = (struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF) % 1_000_000
        return f"{code_int:06d}"

    @staticmethod
    def session_from_cookies(
        sessionid: str,
        *,
        ds_user_id: str | int | None = None,
        device_preset: str = "pixel_8_pro",
    ) -> SessionStorage:
        """Build a SessionStorage + IGT:2 Bearer token from a browser/app sessionid cookie."""
        return SessionStorage.from_cookies(
            sessionid,
            ds_user_id=ds_user_id,
            device_preset=device_preset,
        )

    def login(
        self,
        username: str,
        password: str,
        *,
        totp_seed: str | None = None,
        verification_code: str | None = None,
    ) -> dict:
        """Authenticate an existing account and bind the returned session token to the client.

        Supports optional 2FA via ``totp_seed`` (auto-generated TOTP) or explicit ``verification_code``.
        """
        ts = str(int(time.time()))
        enc_password = f"#PWD_INSTAGRAM:0:{ts}:{password}"
        data = {
            "username": username,
            "enc_password": enc_password,
            "login_attempt_count": "0",
        }
        res = self._client._post("/api/v1/accounts/login/", data=data, signed=True)

        if res.get("two_factor_required"):
            tf = res.get("two_factor_info") or {}
            code = verification_code or (self.totp_code(totp_seed) if totp_seed else None)
            if not code:
                raise AuthError("2FA required: pass totp_seed or verification_code to auth.login().")
            tf_data = {
                "username": username,
                "verification_code": str(code),
                "two_factor_identifier": tf.get("two_factor_identifier", ""),
                "verification_method": "3" if tf.get("totp_two_factor_on") else "1",
            }
            res = self._client._post("/api/v1/accounts/two_factor_login/", data=tf_data, signed=True)

        # Capture IGT:2 token if returned in last response headers
        if self._client._last_auth_token:
            self._client.session_token = self._client._last_auth_token
        return res

    def logout(self) -> dict:
        """Log out the current session."""
        return self._client._post("/api/v1/accounts/logout/", data={"one_tap_app_login": "0"})
