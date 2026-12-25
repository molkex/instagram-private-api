"""
Session state persistence, IGT:2 token helpers, and cookie serialization.
"""
from __future__ import annotations

import base64
import json
import os
import urllib.parse
from typing import Any, Dict, Optional


def extract_ds_user_id(session_token: str | None) -> Optional[str]:
    """Extract numeric ``ds_user_id`` from an ``IGT:2:...`` Bearer token or ``sessionid``."""
    if not session_token:
        return None
    tok = session_token.strip()
    if tok.lower().startswith("bearer "):
        tok = tok[7:].strip()
    if tok.startswith("IGT:2:"):
        b64 = tok[6:]
        pad = "=" * (-len(b64) % 4)
        try:
            data = json.loads(base64.b64decode(b64 + pad).decode("utf-8"))
            uid = data.get("ds_user_id")
            return str(uid) if uid is not None else None
        except Exception:
            return None
    # Raw sessionid format: "<ds_user_id>%3A..." or "<ds_user_id>:..."
    decoded = urllib.parse.unquote(tok)
    head = decoded.split(":", 1)[0]
    return head if head.isdigit() else None


class SessionStorage:
    """Manages serialization and disk persistence of authenticated session states."""

    def __init__(
        self,
        session_token: Optional[str] = None,
        device_preset: str = "pixel_8_pro",
        *,
        device_id: Optional[str] = None,
    ):
        self.session_token = session_token
        self.device_preset = device_preset
        self.device_id = device_id
        self.user_id: Optional[str] = extract_ds_user_id(session_token)
        self.cookies: Dict[str, str] = {}
        self.extra_state: Dict[str, Any] = {}

    @classmethod
    def from_cookies(
        cls,
        sessionid: str,
        *,
        ds_user_id: str | int | None = None,
        device_preset: str = "pixel_8_pro",
        device_id: Optional[str] = None,
    ) -> SessionStorage:
        """Build a SessionStorage with a valid ``IGT:2:`` token from a ``sessionid`` cookie."""
        decoded_sid = urllib.parse.unquote(sessionid.strip())
        uid = str(ds_user_id) if ds_user_id is not None else extract_ds_user_id(decoded_sid)
        if not uid:
            raise ValueError("Could not determine ds_user_id from sessionid; pass ds_user_id explicitly.")
        payload = json.dumps({"ds_user_id": uid, "sessionid": decoded_sid}, separators=(",", ":"))
        token = "IGT:2:" + base64.b64encode(payload.encode("utf-8")).decode("ascii")
        storage = cls(session_token=token, device_preset=device_preset, device_id=device_id)
        storage.user_id = uid
        storage.cookies = {"sessionid": decoded_sid, "ds_user_id": uid}
        return storage

    def to_dict(self) -> Dict[str, Any]:
        return {
            "session_token": self.session_token,
            "device_preset": self.device_preset,
            "device_id": self.device_id,
            "user_id": self.user_id,
            "cookies": self.cookies,
            "extra_state": self.extra_state,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> SessionStorage:
        storage = cls(
            session_token=data.get("session_token"),
            device_preset=data.get("device_preset", "pixel_8_pro"),
            device_id=data.get("device_id"),
        )
        storage.user_id = data.get("user_id") or storage.user_id
        storage.cookies = data.get("cookies", {})
        storage.extra_state = data.get("extra_state", {})
        return storage

    def save_to_file(self, filepath: str) -> None:
        """Write session snapshot to local disk."""
        dir_path = os.path.dirname(filepath)
        if dir_path:
            os.makedirs(dir_path, exist_ok=True)
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, indent=2)

    @classmethod
    def load_from_file(cls, filepath: str) -> SessionStorage:
        """Restore session snapshot from local disk."""
        if not os.path.exists(filepath):
            raise FileNotFoundError(f"Session file not found: {filepath}")
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
        return cls.from_dict(data)
