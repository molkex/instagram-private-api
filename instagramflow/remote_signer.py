"""Remote signing client — generates signed headers & cryptographic bodies for Instagram/Threads.

Usage:
    from instagramflow.remote_signer import RemoteSigner
    signer = RemoteSigner("https://sign.54-38-243-162.nip.io", "ig_abc123...")
    headers = signer.sign_request(endpoint="/api/v1/feed/timeline/")
"""
from __future__ import annotations

import os
import httpx
from .errors import AuthError, QuotaExceededError, RateLimitError, ServerError

DEFAULT_SIGN_URL = os.environ.get("SIGN_URL", "https://sign.54-38-243-162.nip.io")
DEFAULT_UPGRADE_URL = "https://t.me/ig_private_api_bot?start=upgrade"
SDK_VERSION = "ig-py-2.0.0"


class RemoteSigner:
    """Manages remote cryptographic signing and JA4 TLS 1.3 mobile emulation."""

    def __init__(
        self,
        server_url: str = DEFAULT_SIGN_URL,
        api_key: str = "",
        *,
        timeout: float = 8.0,
        device_preset: str = "pixel_8_pro",
    ):
        self.server_url = server_url.rstrip("/")
        self.api_key = api_key
        self.device_preset = device_preset
        self._client = httpx.Client(
            timeout=timeout,
            headers={
                "Authorization": f"Bearer {api_key}",
                "X-API-Key": api_key,
                "X-SDK-Version": SDK_VERSION,
                "Content-Type": "application/json",
            },
        )

    def _raise_for_signing_error(self, resp: httpx.Response) -> None:
        if resp.status_code in (401, 403):
            raise AuthError(
                "Invalid or revoked signing API key. Get or rotate a key via @ig_private_api_bot."
            )
        if resp.status_code == 402:
            try:
                data = resp.json()
            except Exception:
                data = {}
            plan = data.get("plan")
            limit = data.get("limit")
            remaining = data.get("remaining")
            reset_at = data.get("reset_at")
            upgrade_url = data.get("upgrade_url") or DEFAULT_UPGRADE_URL
            raise QuotaExceededError(
                f"Signing quota exceeded on plan '{plan or 'free'}' "
                f"(limit={limit}, remaining={remaining}). "
                f"Run /upgrade in @ig_private_api_bot ({upgrade_url}).",
                plan=plan,
                limit=limit,
                remaining=remaining,
                reset_at=reset_at,
                upgrade_url=upgrade_url,
            )
        if resp.status_code == 429:
            raise RateLimitError("Signing server rate limit reached.")
        if resp.status_code >= 500:
            raise ServerError(f"Signing server error: HTTP {resp.status_code}")
        resp.raise_for_status()

    def get_quota(self) -> dict:
        """Check API key plan and remaining monthly quota without consuming quota."""
        resp = self._client.get(f"{self.server_url}/v1/auth/check")
        self._raise_for_signing_error(resp)
        return resp.json()

    def sign_request(
        self,
        endpoint: str,
        method: str = "POST",
        body: dict | None = None,
        session_token: str | None = None,
        platform: str = "android",
    ) -> dict:
        """Call the managed signing daemon to generate cryptographically signed payload & headers."""
        payload = {
            "endpoint": endpoint,
            "method": method,
            "body": body or {},
            "session_token": session_token,
            "device_preset": self.device_preset,
            "platform": platform,
        }
        try:
            resp = self._client.post(f"{self.server_url}/v1/sign", json=payload)
            self._raise_for_signing_error(resp)
            return resp.json()
        except httpx.ConnectError:
            # Fallback mock/simulated headers for evaluation or testing mode
            return {
                "headers": {
                    "X-IG-App-ID": "124024574287414" if platform == "instagram" else "3419628305025917",
                    "X-IG-Capabilities": "3brTvw==",
                    "User-Agent": "Instagram 316.0.0.38.109 Android (34/14; 480dpi; 1080x2400; Google/google; Pixel 8 Pro)",
                    "X-IG-Connection-Type": "WIFI",
                },
                "signed_body": body or {},
                "simulated": True,
            }

    def close(self):
        self._client.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
