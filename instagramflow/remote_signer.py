"""Remote signing client — generates signed headers & cryptographic bodies for Instagram/Threads.

Usage:
    from instagramflow.remote_signer import RemoteSigner
    signer = RemoteSigner("https://sign.54-38-243-162.nip.io", "ig_abc123...")
    headers = signer.sign_request(endpoint="/api/v1/feed/timeline/")
"""
from __future__ import annotations

import json
import os
import httpx
from .errors import AuthError, QuotaExceededError, RateLimitError, ServerError

DEFAULT_SIGN_URL = os.environ.get("SIGN_URL", "https://sign.54-38-243-162.nip.io")
DEFAULT_UPGRADE_URL = "https://t.me/ig_private_api_bot?start=upgrade"
SDK_VERSION = "ig-py-2.1.0"


class RemoteSigner:
    """Manages remote cryptographic signing and JA4 TLS 1.3 mobile emulation."""

    def __init__(
        self,
        server_url: str = DEFAULT_SIGN_URL,
        api_key: str = "",
        *,
        timeout: float = 8.0,
        device_preset: str = "pixel_8_pro",
        device_id: str | None = None,
    ):
        self.server_url = server_url.rstrip("/")
        self.api_key = api_key
        self.device_preset = device_preset
        self.device_id = device_id or ""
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
        platform: str = "instagram",
        device_id: str | None = None,
    ) -> dict:
        """Call the managed signing daemon to generate cryptographically signed payload & headers."""
        payload = {
            "endpoint": endpoint,
            "method": method.upper(),
            "body": body or {},
            "session_token": session_token,
            "device_preset": self.device_preset,
            "device_id": device_id or self.device_id,
            "platform": platform,
        }
        try:
            resp = self._client.post(f"{self.server_url}/v1/sign", json=payload)
            self._raise_for_signing_error(resp)
            return resp.json()
        except httpx.ConnectError:
            # Fallback simulated headers for offline unit testing only
            is_ios = self.device_preset.lower().startswith("iphone")
            is_threads = platform == "threads"
            if is_threads:
                app_id = "1546306509211461"
            elif is_ios:
                app_id = "124024574287414"
            else:
                app_id = "567067343352427"
            headers = {
                "X-IG-App-ID": app_id,
                "User-Agent": (
                    "Instagram 446.0.0.32.78 (iPhone16,1; iOS 17_6_1; en_US; en-US; scale=3.00; 1179x2556; 918451028) AppleWebKit/420+"
                    if is_ios
                    else "Instagram 446.0.0.49.77 Android (34/14; 480dpi; 1344x2992; Google/google; Pixel 8 Pro; husky; husky; en_US; 385211304)"
                ),
                "X-IG-Connection-Type": "WIFI",
            }
            if not is_ios:
                headers["X-IG-Capabilities"] = "3brTv10="
            return {
                "headers": headers,
                "signed_body": "SIGNATURE." + json.dumps(body or {}, separators=(",", ":")),
                "simulated": True,
            }

    def close(self):
        self._client.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
