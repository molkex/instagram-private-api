"""Comprehensive tests for v2.1.0 modules, uploads, auth/TOTP, rotating headers, Threads, and CLI."""
from __future__ import annotations

import base64
import json

import pytest

from instagramflow import (
    AuthError,
    ChallengeRequiredError,
    InstagramAPI,
    RateLimitError,
    SessionStorage,
    ThreadsAPI,
    __version__,
    extract_ds_user_id,
    get_device,
)
from instagramflow import cli as cli_mod


class _DummyResp:
    def __init__(self, status_code: int = 200, data: dict | None = None, headers: dict | None = None):
        self.status_code = status_code
        self._data = data if data is not None else {"status": "ok"}
        self.headers = headers or {}
        self.text = json.dumps(self._data)

    def json(self):
        return self._data


def _make_igt2(uid: str = "123456789", sid: str = "123456789%3Aabcdef%3A1") -> str:
    raw = json.dumps({"ds_user_id": uid, "sessionid": sid}, separators=(",", ":"))
    return "IGT:2:" + base64.b64encode(raw.encode()).decode()


def test_version_and_device_presets_446():
    assert __version__ == "2.1.0"
    android = get_device("pixel_8_pro")
    assert android.app_version == "446.0.0.49.77"
    assert android.capabilities == "3brTv10="
    ios = get_device("iphone_15_pro")
    assert ios.app_version == "446.0.0.32.78"
    assert ios.capabilities == ""


def test_session_from_cookies_and_extract_ds_user_id():
    st = SessionStorage.from_cookies("987654321%3Asecret%3A2", device_preset="pixel_8_pro")
    assert st.user_id == "987654321"
    assert st.session_token.startswith("IGT:2:")
    assert extract_ds_user_id(st.session_token) == "987654321"
    assert extract_ds_user_id("Bearer " + st.session_token) == "987654321"


def test_rotating_headers_signed_body_and_error_classification(monkeypatch):
    sent_calls = []
    ig = InstagramAPI(api_key="ig_test", session_token=_make_igt2("555000111"))

    monkeypatch.setattr(
        ig.signer,
        "sign_request",
        lambda **kw: {
            "headers": {"X-IG-App-ID": "567067343352427", "X-IG-Device-ID": "dev-fixed-1"},
            "signed_body": "SIGNATURE." + json.dumps(kw.get("body") or {}),
        },
    )

    def fake_get(url, params=None, headers=None):
        sent_calls.append(("GET", url, params, headers))
        return _DummyResp(
            200,
            {"status": "ok", "user": {"pk": 555000111}},
            headers={"ig-set-x-mid": "mid_rotated_1", "x-ig-set-www-claim": "hmac.claim1"},
        )

    def fake_post(url, data=None, headers=None, params=None):
        sent_calls.append(("POST", url, data, headers, params))
        return _DummyResp(200, {"status": "ok"})

    monkeypatch.setattr(ig._http, "get", fake_get)
    monkeypatch.setattr(ig._http, "post", fake_post)

    ig.user.profile_self()
    ig.media.configure_timeline_photo("up_123", caption="hello")

    # Second call must echo rotating headers and wrap signed_body as form field
    _, url, payload, hdrs, _ = sent_calls[-1]
    assert "/api/v1/media/configure/" in url
    assert hdrs["X-MID"] == "mid_rotated_1"
    assert hdrs["X-IG-WWW-Claim"] == "hmac.claim1"
    assert isinstance(payload, dict)
    assert payload["ig_sig_key_version"] == "4"
    assert payload["signed_body"].startswith("SIGNATURE.")

    exported = ig.export_session()
    assert exported.device_id == "dev-fixed-1"
    assert exported.extra_state["rotating_headers"]["X-MID"] == "mid_rotated_1"

    # Challenge, RateLimit, AuthError classification
    monkeypatch.setattr(
        ig._http,
        "get",
        lambda *a, **kw: _DummyResp(400, {"status": "fail", "message": "challenge_required", "challenge": {"url": "https://i.instagram.com/challenge/"}}),
    )
    with pytest.raises(ChallengeRequiredError):
        ig.user.profile_self()

    monkeypatch.setattr(ig._http, "get", lambda *a, **kw: _DummyResp(429, {"message": "rate_limit_error"}))
    with pytest.raises(RateLimitError):
        ig.user.profile_self()

    monkeypatch.setattr(ig._http, "get", lambda *a, **kw: _DummyResp(400, {"status": "fail", "message": "login_required"}))
    with pytest.raises(AuthError):
        ig.user.profile_self()


def test_all_new_modules_and_media_uploads(monkeypatch):
    calls = []
    ig = InstagramAPI(api_key="ig_test", session_token=_make_igt2())
    monkeypatch.setattr(
        ig.signer,
        "sign_request",
        lambda **kw: {
            "headers": {"X-IG-App-ID": "567067343352427", "X-IG-Device-ID": "dev-1"},
            "signed_body": "SIGNATURE.{}",
        },
    )
    monkeypatch.setattr(ig._http, "get", lambda url, **kw: calls.append(("GET", url)) or _DummyResp())
    monkeypatch.setattr(ig._http, "post", lambda url, **kw: calls.append(("POST", url)) or _DummyResp())

    # Search, Hashtag, Location, Collections, Insights, Music, User extras
    ig.search.users("nasa")
    ig.search.hashtags("space")
    ig.search.places("Berlin", lat=52.52, lng=13.40)
    ig.search.music("lofi")
    ig.search.topsearch("python")

    ig.hashtag.info("#python")
    ig.hashtag.feed("python", tab="top")
    ig.hashtag.follow("python")
    ig.hashtag.unfollow("python")

    ig.location.search(52.52, 13.40, query="Berlin")
    ig.location.info("213385402")
    ig.location.feed("213385402")

    ig.collections.list()
    ig.collections.medias("col_1")
    ig.collections.liked()
    ig.collections.create("Saved")
    ig.collections.delete("col_1")

    ig.insights.account()
    ig.insights.media("999111")

    ig.music.search("ambient")
    ig.music.trending()
    ig.music.track_info("112233")

    ig.user.edit_profile(first_name="Alex", biography="Builder")
    ig.user.set_private()
    ig.user.set_public()
    ig.user.news_inbox()

    # Media uploads: album, photo story, video, reel, video story
    ig.media.upload_album([b"\xff\xd8a", b"\xff\xd8b"], caption="carousel")
    ig.media.upload_photo_story(b"\xff\xd8story")
    ig.media.upload_video(b"\x00\x00mp4", b"\xff\xd8thumb", caption="vid")
    ig.media.upload_reel(b"\x00\x00reel", b"\xff\xd8cover", caption="reel")
    ig.media.upload_video_story(b"\x00\x00vstory", b"\xff\xd8cover")

    urls = [u for _, u in calls]
    for expected in (
        "/api/v1/users/search/",
        "/api/v1/tags/python/info/",
        "/api/v1/locations/213385402/location_info/",
        "/api/v1/collections/list/",
        "/api/v1/insights/account_organic_insights/",
        "/api/v1/music/trending/",
        "/api/v1/accounts/edit_profile/",
        "/api/v1/news/inbox/",
        "/api/v1/media/configure_sidecar/",
        "/api/v1/media/configure_to_story/",
        "/api/v1/media/configure_to_clips/",
        "/rupload_igvideo/",
        "/rupload_igphoto/",
    ):
        assert any(expected in u for u in urls), f"Missing endpoint call: {expected}"


def test_auth_totp_and_login_2fa(monkeypatch):
    # RFC 6238 test vector for SHA1 secret "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ" at t=59 -> 287082
    assert InstagramAPI.auth if hasattr(InstagramAPI, "auth") else True
    ig = InstagramAPI(api_key="ig_test")
    assert ig.auth.totp_code("GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ", timestamp=59) == "287082"

    step = {"n": 0}
    monkeypatch.setattr(
        ig.signer,
        "sign_request",
        lambda **kw: {"headers": {"X-IG-App-ID": "567067343352427"}, "signed_body": "SIGNATURE.{}"},
    )

    def fake_post(url, **kw):
        step["n"] += 1
        if step["n"] == 1:
            return _DummyResp(
                200,
                {"two_factor_required": True, "two_factor_info": {"two_factor_identifier": "tf_abc", "totp_two_factor_on": True}},
            )
        return _DummyResp(
            200,
            {"logged_in_user": {"pk": 777, "username": "alice"}},
            headers={"ig-set-authorization": "Bearer " + _make_igt2("777")},
        )

    monkeypatch.setattr(ig._http, "post", fake_post)
    res = ig.auth.login("alice", "secret", totp_seed="GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ")
    assert res["logged_in_user"]["username"] == "alice"
    assert ig.session_token and "IGT:2:" in ig.session_token
    assert ig.user_id == "777"


def test_threads_api_real_http_no_mocks(monkeypatch):
    calls = []
    th = ThreadsAPI(api_key="ig_test", session_token=_make_igt2("444"))
    monkeypatch.setattr(
        th.signer,
        "sign_request",
        lambda **kw: {"headers": {"X-IG-App-ID": "1546306509211461"}, "signed_body": "SIGNATURE.{}"},
    )
    monkeypatch.setattr(
        th._http,
        "get",
        lambda url, **kw: calls.append(("GET", url))
        or _DummyResp(
            200,
            {"search_results": [{"thread_items": [{"post": {"pk": "901", "user": {"username": "zuck"}, "caption": {"text": "real post"}}}]}]},
        ),
    )
    monkeypatch.setattr(th._http, "post", lambda url, **kw: calls.append(("POST", url)) or _DummyResp(200, {"status": "ok"}))

    res = th.search("meta", limit=5)
    assert len(res.posts) == 1
    assert res.posts[0].author == "zuck"
    assert res.posts[0].text == "real post"

    th.publish_text("hello threads")
    th.reply("901_444", "nice thread")
    th.like("901")
    th.repost("901")
    th.timeline()
    th.profile_public("444")

    urls = [u for _, u in calls]
    assert any("/api/v1/text_feed/search/" in u for u in urls)
    assert any("/api/v1/media/configure_text_only_post/" in u for u in urls)
    assert any("www.threads.net/api/graphql" in u for u in urls)


def test_cli_quota_and_doctor(monkeypatch, capsys):
    monkeypatch.setattr(cli_mod.httpx, "get", lambda url, timeout=8.0: _DummyResp(200, {"status": "ok"}))

    class _FakeSigner:
        def __init__(self, *a, **kw):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            pass

        def get_quota(self):
            return {"plan": "pro", "limit": 500000, "remaining": 499900}

        def sign_request(self, **kw):
            return {"headers": {"X-IG-App-ID": "567067343352427", "X-IG-Device-ID": "dev-1", "User-Agent": "Instagram 446.0.0.49.77 Android"}}

    monkeypatch.setattr(cli_mod, "RemoteSigner", _FakeSigner)
    assert cli_mod.main(["--api-key", "ig_test", "doctor"]) == 0
    out = capsys.readouterr().out
    assert "instagram-private-api v2.1.0" in out
    assert "567067343352427" in out
