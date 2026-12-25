"""ThreadsAPI client — real mobile REST & web GraphQL protocol engine for Threads."""
from __future__ import annotations

import json
import time

import httpx
from pydantic import BaseModel

from .errors import AuthError, RateLimitError, ServerError
from .remote_signer import DEFAULT_SIGN_URL, RemoteSigner
from .session import extract_ds_user_id

_THREADS_WEB_APP_ID = "238260118697367"
_DOC_ID_USER_PROFILE = "23996318473300828"
_DOC_ID_USER_THREADS = "6232751443445612"
_DOC_ID_GET_THREAD = "5587632691339264"
_REPLY_CONTROL = {"everyone": 0, "accounts_you_follow": 1, "mentioned_only": 2}


class ThreadPost(BaseModel):
    id: str
    author: str
    text: str
    like_count: int = 0
    reply_count: int = 0
    published_at: str | None = None


class ThreadSearchResult(BaseModel):
    query: str
    posts: list[ThreadPost]


class ThreadsAPI:
    """Headless Threads (com.instagram.barcelona) Protocol Client."""

    BASE_URL = "https://i.instagram.com"
    GRAPHQL_URL = "https://www.threads.net/api/graphql"

    def __init__(
        self,
        api_key: str,
        *,
        session_token: str | None = None,
        signing_server: str = DEFAULT_SIGN_URL,
        device_preset: str = "pixel_8_pro",
        device_id: str | None = None,
        proxy: str | None = None,
        timeout: float = 12.0,
    ):
        self.api_key = api_key
        self.session_token = session_token
        self.device_preset = device_preset
        self.device_id = device_id
        self.user_id = extract_ds_user_id(session_token)
        self.signer = RemoteSigner(
            signing_server,
            api_key,
            device_preset=device_preset,
            device_id=device_id,
        )

        client_kwargs = {"timeout": timeout}
        if proxy:
            client_kwargs["proxy"] = proxy
        self._http = httpx.Client(**client_kwargs)

    def _auth_headers(self, signed: dict) -> dict[str, str]:
        headers = dict(signed.get("headers", {}))
        if self.session_token:
            tok = self.session_token.strip()
            headers["Authorization"] = tok if tok.lower().startswith("bearer ") else f"Bearer {tok}"
        if not self.device_id and headers.get("X-IG-Device-ID"):
            self.device_id = headers["X-IG-Device-ID"]
            self.signer.device_id = self.device_id
        return headers

    def _handle(self, resp: httpx.Response) -> dict:
        if resp.status_code == 429:
            raise RateLimitError("Threads rate limit encountered.")
        if resp.status_code == 401:
            raise AuthError("Threads authentication failed or session expired.")
        if resp.status_code >= 500:
            raise ServerError(f"Threads server error: HTTP {resp.status_code}")
        try:
            body = resp.json()
        except Exception:
            return {"status": "ok", "status_code": resp.status_code, "text": resp.text[:200]}
        if isinstance(body, dict) and body.get("message") == "login_required":
            raise AuthError("login_required")
        return body

    def _get(self, path: str, params: dict | None = None) -> dict:
        signed = self.signer.sign_request(
            endpoint=path,
            method="GET",
            session_token=self.session_token,
            platform="threads",
            device_id=self.device_id,
        )
        resp = self._http.get(f"{self.BASE_URL}{path}", params=params, headers=self._auth_headers(signed))
        return self._handle(resp)

    def _post(self, path: str, data: dict | None = None, *, signed: bool = False) -> dict:
        sign_res = self.signer.sign_request(
            endpoint=path,
            method="POST",
            body=data,
            session_token=self.session_token,
            platform="threads",
            device_id=self.device_id,
        )
        headers = self._auth_headers(sign_res)
        if signed:
            sb = sign_res.get("signed_body")
            payload = (
                {"ig_sig_key_version": "4", "signed_body": sb}
                if isinstance(sb, str)
                else {"ig_sig_key_version": "4", "signed_body": "SIGNATURE." + json.dumps(data or {}, separators=(",", ":"))}
            )
        else:
            payload = dict(data or {})
        resp = self._http.post(f"{self.BASE_URL}{path}", data=payload, headers=headers)
        return self._handle(resp)

    def _graphql(self, doc_id: str, variables: dict) -> dict:
        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
            ),
            "X-IG-App-ID": _THREADS_WEB_APP_ID,
            "Content-Type": "application/x-www-form-urlencoded",
        }
        resp = self._http.post(
            self.GRAPHQL_URL,
            data={"variables": json.dumps(variables), "doc_id": doc_id},
            headers=headers,
        )
        return self._handle(resp)

    def profile(self, user_id: str | int) -> dict:
        """Fetch authenticated Threads user profile."""
        return self._get(
            f"/api/v1/users/{user_id}/info/",
            params={"is_prefetch": "false", "entry_point": "profile", "from_module": "ProfileViewModel"},
        )

    def profile_public(self, user_id: str | int) -> dict:
        """Fetch public Threads profile via web GraphQL (no session required)."""
        data = self._graphql(_DOC_ID_USER_PROFILE, {"userID": str(user_id)})
        return ((data.get("data") or {}).get("userData") or {}).get("user", data)

    def user_threads(self, user_id: str | int, *, max_id: str | None = None) -> dict:
        """Fetch a user's Threads posts."""
        params = {"max_id": max_id} if max_id else None
        return self._get(f"/api/v1/text_feed/{user_id}/profile/", params=params)

    def user_replies(self, user_id: str | int, *, max_id: str | None = None) -> dict:
        """Fetch a user's Threads replies."""
        params = {"max_id": max_id} if max_id else None
        return self._get(f"/api/v1/text_feed/{user_id}/profile/replies/", params=params)

    def get_thread(self, post_id: str | int) -> dict:
        """Fetch a public thread view via web GraphQL."""
        return self._graphql(_DOC_ID_GET_THREAD, {"postID": str(post_id)})

    def search_users(self, query: str) -> dict:
        """Search Threads users."""
        return self._get("/api/v1/users/search/", params={"q": query})

    def search(self, query: str, limit: int = 10) -> ThreadSearchResult:
        """Search Threads posts via mobile text search endpoint."""
        raw = self._get("/api/v1/text_feed/search/", params={"q": query, "count": str(limit)})
        items = raw.get("search_results") or raw.get("items") or []
        posts: list[ThreadPost] = []
        for item in items[:limit]:
            thread = item.get("thread") or item
            t_items = thread.get("thread_items") or [thread]
            first = t_items[0] if t_items else {}
            post = first.get("post") or first
            caption = post.get("caption") or {}
            user = post.get("user") or {}
            posts.append(
                ThreadPost(
                    id=str(post.get("pk") or post.get("id") or ""),
                    author=str(user.get("username") or ""),
                    text=str(caption.get("text") if isinstance(caption, dict) else caption or ""),
                    like_count=int(post.get("like_count") or 0),
                    reply_count=int((post.get("text_post_app_info") or {}).get("direct_reply_count") or 0),
                )
            )
        return ThreadSearchResult(query=query, posts=posts)

    def publish_text(
        self,
        text: str,
        *,
        reply_to_post_id: str | None = None,
        link_url: str | None = None,
        reply_control: str = "everyone",
    ) -> dict:
        """Publish a new Threads text post or reply."""
        upload_id = str(int(time.time() * 1000))
        app_info: dict = {"reply_control": _REPLY_CONTROL.get(reply_control, 0)}
        if link_url:
            app_info["link_attachment_url"] = link_url
        if reply_to_post_id:
            app_info["reply_id"] = str(reply_to_post_id).split("_", 1)[0]
        body = {
            "publish_mode": "text_post",
            "text_post_app_info": json.dumps(app_info, separators=(",", ":")),
            "caption": text,
            "upload_id": upload_id,
            "source_type": "4",
        }
        if self.user_id:
            body["_uid"] = self.user_id
        return self._post("/api/v1/media/configure_text_only_post/", data=body, signed=True)

    def reply(self, parent_post_id: str, text: str, *, reply_control: str = "everyone") -> dict:
        """Reply to any Threads post."""
        return self.publish_text(text, reply_to_post_id=parent_post_id, reply_control=reply_control)

    def delete(self, post_id: str | int) -> dict:
        """Delete an owned Threads post."""
        return self._post(f"/api/v1/media/{post_id}/delete/", data={"media_id": str(post_id)})

    def like(self, post_id: str | int) -> dict:
        """Like a Threads post."""
        return self._post(f"/api/v1/media/{post_id}/like/", data={"media_id": str(post_id)})

    def unlike(self, post_id: str | int) -> dict:
        """Unlike a Threads post."""
        return self._post(f"/api/v1/media/{post_id}/unlike/", data={"media_id": str(post_id)})

    def repost(self, post_id: str | int) -> dict:
        """Repost a Threads post."""
        return self._post("/api/v1/repost/create_repost/", data={"media_id": str(post_id)})

    def unrepost(self, post_id: str | int) -> dict:
        """Remove a repost."""
        return self._post("/api/v1/repost/delete_text_app_repost/", data={"original_media_id": str(post_id)})

    def timeline(self, *, max_id: str | None = None) -> dict:
        """Fetch authenticated Threads timeline."""
        data = {"pagination_source": "text_post_feed_threads"}
        if max_id:
            data["max_id"] = max_id
        return self._post("/api/v1/feed/text_post_app_timeline/", data=data)

    def close(self):
        self._http.close()
        self.signer.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
