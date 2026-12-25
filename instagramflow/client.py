"""Main InstagramAPI client class."""
from __future__ import annotations

import json
import random
import time
import uuid
from pathlib import Path

import httpx
try:
    from curl_cffi.requests import Session as _CurlSession
except ImportError:  # pragma: no cover - fallback when curl_cffi is not installed
    _CurlSession = None

from .remote_signer import DEFAULT_SIGN_URL, RemoteSigner
from .errors import AuthError, ChallengeRequiredError, RateLimitError, ServerError
from .session import SessionStorage, extract_ds_user_id
from .modules.auth import AuthModule
from .modules.collections import CollectionsModule
from .modules.comment import CommentModule
from .modules.direct import DirectModule
from .modules.feed import FeedModule
from .modules.friendship import FriendshipModule
from .modules.hashtag import HashtagModule
from .modules.insights import InsightsModule
from .modules.location import LocationModule
from .modules.media import MediaModule
from .modules.music import MusicModule
from .modules.note import NoteModule
from .modules.search import SearchModule
from .modules.story import StoryModule
from .modules.user import UserModule
from .modules.warmup import WarmupModule

_ROTATING_HEADER_MAP = {
    "ig-set-x-mid": "X-MID",
    "x-ig-set-www-claim": "X-IG-WWW-Claim",
    "ig-set-ig-u-rur": "IG-U-RUR",
    "ig-set-ig-u-shbid": "IG-U-SHBID",
    "ig-set-ig-u-shbts": "IG-U-SHBTS",
    "ig-set-ig-u-ig-direct-regionhint": "IG-U-IG-Direct-RegionHint",
}


class InstagramAPI:
    """Headless Instagram Mobile Protocol Client (Android 14 / iOS 17 · v446.x)."""

    BASE_URL = "https://i.instagram.com"

    def __init__(
        self,
        api_key: str,
        *,
        session_token: str | None = None,
        session: SessionStorage | None = None,
        signing_server: str = DEFAULT_SIGN_URL,
        device_preset: str = "pixel_8_pro",
        device_id: str | None = None,
        proxy: str | None = None,
        rate_limit: float | None = None,
        timeout: float = 15.0,
    ):
        self.api_key = api_key
        if session is not None:
            session_token = session_token or session.session_token
            device_preset = session.device_preset or device_preset
            device_id = device_id or session.device_id
        self.session_token = session_token
        self.device_preset = device_preset
        self.device_id = device_id
        self.user_id = extract_ds_user_id(session_token)
        self._rotating_headers: dict[str, str] = {}
        self._last_auth_token: str | None = None
        if session is not None and isinstance(session.extra_state.get("rotating_headers"), dict):
            self._rotating_headers.update(session.extra_state["rotating_headers"])

        self.signer = RemoteSigner(
            signing_server,
            api_key,
            device_preset=device_preset,
            device_id=device_id,
        )

        if _CurlSession is not None:
            impersonate = "safari17_0" if device_preset.lower().startswith("iphone") else "chrome131_android"
            try:
                curl_kwargs = {"impersonate": impersonate, "timeout": timeout}
                if proxy:
                    curl_kwargs["proxies"] = {"http": proxy, "https": proxy}
                self._http = _CurlSession(**curl_kwargs)
            except Exception:
                curl_kwargs = {"impersonate": "chrome", "timeout": timeout}
                if proxy:
                    curl_kwargs["proxies"] = {"http": proxy, "https": proxy}
                self._http = _CurlSession(**curl_kwargs)
        else:
            client_kwargs = {"timeout": timeout}
            if proxy:
                client_kwargs["proxy"] = proxy
            self._http = httpx.Client(**client_kwargs)

        # Initialize all 16 submodules
        self.auth = AuthModule(self)
        self.user = UserModule(self)
        self.feed = FeedModule(self)
        self.direct = DirectModule(self)
        self.media = MediaModule(self)
        self.friendship = FriendshipModule(self)
        self.warmup = WarmupModule(self)
        self.comment = CommentModule(self)
        self.story = StoryModule(self)
        self.note = NoteModule(self)
        self.search = SearchModule(self)
        self.hashtag = HashtagModule(self)
        self.location = LocationModule(self)
        self.collections = CollectionsModule(self)
        self.insights = InsightsModule(self)
        self.music = MusicModule(self)

    def get_quota(self) -> dict:
        """Return signing API key plan and remaining monthly quota without consuming units."""
        return self.signer.get_quota()

    def export_session(self) -> SessionStorage:
        """Snapshot current session_token, device_id, and rotating headers for persistence."""
        st = SessionStorage(
            session_token=self.session_token,
            device_preset=self.device_preset,
            device_id=self.device_id,
        )
        st.user_id = self.user_id or extract_ds_user_id(self.session_token)
        st.extra_state["rotating_headers"] = dict(self._rotating_headers)
        return st

    def _prepare_headers(self, signed: dict) -> dict[str, str]:
        headers = dict(signed.get("headers", {}))
        headers.update(self._rotating_headers)
        if self.session_token:
            tok = self.session_token.strip()
            headers["Authorization"] = tok if tok.lower().startswith("bearer ") else f"Bearer {tok}"
        if not self.device_id and headers.get("X-IG-Device-ID"):
            self.device_id = headers["X-IG-Device-ID"]
            self.signer.device_id = self.device_id
        return headers

    def _capture_response_headers(self, resp) -> None:
        raw_headers = getattr(resp, "headers", None)
        if not raw_headers:
            return
        for src_lower, dst_name in _ROTATING_HEADER_MAP.items():
            val = raw_headers.get(src_lower)
            if val:
                self._rotating_headers[dst_name] = val
        auth_tok = raw_headers.get("ig-set-authorization")
        if auth_tok:
            self._last_auth_token = auth_tok
            self.user_id = extract_ds_user_id(auth_tok) or self.user_id

    def _get(self, path: str, params: dict | None = None) -> dict:
        signed = self.signer.sign_request(
            endpoint=path,
            method="GET",
            session_token=self.session_token,
            platform="instagram",
            device_id=self.device_id,
        )
        headers = self._prepare_headers(signed)
        resp = self._http.get(f"{self.BASE_URL}{path}", params=params, headers=headers)
        return self._handle_response(resp)

    def _post(
        self,
        path: str,
        data: dict | None = None,
        *,
        signed: bool = False,
        params: dict | None = None,
    ) -> dict:
        sign_res = self.signer.sign_request(
            endpoint=path,
            method="POST",
            body=data,
            session_token=self.session_token,
            platform="instagram",
            device_id=self.device_id,
        )
        headers = self._prepare_headers(sign_res)
        if signed:
            sb = sign_res.get("signed_body")
            if isinstance(sb, str):
                payload = {"ig_sig_key_version": "4", "signed_body": sb}
            elif isinstance(sb, dict):
                payload = sb
            else:
                payload = {
                    "ig_sig_key_version": "4",
                    "signed_body": "SIGNATURE." + json.dumps(data or {}, separators=(",", ":")),
                }
        else:
            payload = dict(data or {})
            if self.device_id and "_uuid" not in payload:
                payload["_uuid"] = self.device_id

        kw = {"headers": headers, "data": payload}
        if params:
            kw["params"] = params
        resp = self._http.post(f"{self.BASE_URL}{path}", **kw)
        return self._handle_response(resp)

    def _rupload_photo(self, photo_path_or_bytes, *, upload_id: str | None = None) -> str:
        """Upload raw JPEG bytes to rupload_igphoto and return upload_id."""
        data = (
            Path(photo_path_or_bytes).read_bytes()
            if isinstance(photo_path_or_bytes, (str, Path))
            else photo_path_or_bytes
        )
        upload_id = upload_id or str(int(time.time() * 1000))
        name = f"{upload_id}_0_{random.randint(1000000000, 9999999999)}"
        path = f"/rupload_igphoto/{name}"
        sign_res = self.signer.sign_request(
            endpoint=path,
            method="POST",
            session_token=self.session_token,
            platform="instagram",
            device_id=self.device_id,
        )
        headers = self._prepare_headers(sign_res)
        headers.update({
            "X-Instagram-Rupload-Params": json.dumps({
                "upload_id": upload_id,
                "media_type": "1",
                "retry_context": json.dumps({
                    "num_step_auto_retry": 0,
                    "num_reupload": 0,
                    "num_step_manual_retry": 0,
                }),
                "image_compression": json.dumps({"lib_name": "moz", "lib_version": "3.1.m", "quality": "80"}),
                "xsharing_user_ids": "[]",
            }),
            "X-Entity-Type": "image/jpeg",
            "X-Entity-Name": name,
            "X-Entity-Length": str(len(data)),
            "X_FB_PHOTO_WATERFALL_ID": str(uuid.uuid4()),
            "Offset": "0",
            "Content-Type": "application/octet-stream",
        })
        kw = {"content": data} if isinstance(self._http, httpx.Client) else {"data": data}
        resp = self._http.post(f"{self.BASE_URL}{path}", headers=headers, **kw)
        self._handle_response(resp)
        return upload_id

    def _rupload_video(
        self,
        video_path_or_bytes,
        *,
        upload_id: str | None = None,
        for_clips: bool = False,
        for_story: bool = False,
        width: int = 1080,
        height: int = 1920,
        duration_ms: int = 0,
    ) -> str:
        """Upload raw MP4 bytes to rupload_igvideo and return upload_id."""
        data = (
            Path(video_path_or_bytes).read_bytes()
            if isinstance(video_path_or_bytes, (str, Path))
            else video_path_or_bytes
        )
        upload_id = upload_id or str(int(time.time() * 1000))
        name = f"{upload_id}_0_{random.randint(1000000000, 9999999999)}"
        path = f"/rupload_igvideo/{name}"
        sign_res = self.signer.sign_request(
            endpoint=path,
            method="POST",
            session_token=self.session_token,
            platform="instagram",
            device_id=self.device_id,
        )
        headers = self._prepare_headers(sign_res)
        rupload_params = {
            "upload_id": upload_id,
            "media_type": "2",
            "retry_context": json.dumps({
                "num_step_auto_retry": 0,
                "num_reupload": 0,
                "num_step_manual_retry": 0,
            }),
            "xsharing_user_ids": "[]",
            "upload_media_width": str(width),
            "upload_media_height": str(height),
        }
        if for_story:
            rupload_params["for_album"] = "1"
        if for_clips:
            rupload_params["is_clips_video"] = "1"
            rupload_params["share_type"] = "reels"
            if duration_ms:
                rupload_params["upload_media_duration_ms"] = str(duration_ms)
        headers.update({
            "X-Instagram-Rupload-Params": json.dumps(rupload_params),
            "X-Entity-Type": "video/mp4",
            "X-Entity-Name": name,
            "X-Entity-Length": str(len(data)),
            "Offset": "0",
            "Content-Type": "application/octet-stream",
        })
        kw = {"content": data} if isinstance(self._http, httpx.Client) else {"data": data}
        resp = self._http.post(f"{self.BASE_URL}{path}", headers=headers, **kw)
        self._handle_response(resp)
        return upload_id

    def _handle_response(self, resp) -> dict:
        self._capture_response_headers(resp)
        try:
            body = resp.json()
        except Exception:
            body = {"status": "ok", "status_code": resp.status_code, "text": getattr(resp, "text", "")[:200]}

        msg = (body.get("message") if isinstance(body, dict) else "") or ""
        if msg == "challenge_required" or (isinstance(body, dict) and "challenge" in body and body.get("status") == "fail"):
            ch = body.get("challenge") or {}
            raise ChallengeRequiredError(
                "Instagram challenge_required checkpoint triggered.",
                challenge_url=ch.get("url") or ch.get("api_path"),
            )
        if resp.status_code == 429 or msg in ("rate_limit_error", "feedback_required"):
            ra = getattr(resp, "headers", {}).get("retry-after") if getattr(resp, "headers", None) else None
            raise RateLimitError(
                msg or "Rate limit encountered on Instagram mobile endpoint.",
                retry_after=int(ra) if ra and str(ra).isdigit() else None,
            )
        if resp.status_code == 401 or msg == "login_required":
            raise AuthError(msg or "Instagram authentication failed or session expired.")
        if resp.status_code >= 500:
            raise ServerError(f"Instagram upstream error: HTTP {resp.status_code}")
        return body

    def close(self):
        self._http.close()
        self.signer.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
