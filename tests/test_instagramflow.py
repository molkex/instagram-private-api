import pytest
from unittest.mock import MagicMock
from instagramflow.client import InstagramAPI
from instagramflow.modules.comment import CommentModule
from instagramflow.modules.story import StoryModule
from instagramflow.modules.note import NoteModule
from instagramflow.modules.media import MediaModule
from instagramflow.devices import get_device, list_presets, DEVICE_CATALOG
from instagramflow.session import SessionStorage
from instagramflow.types import UserSummary, MediaItem, CommentItem
from instagramflow.modules.friendship import FriendshipModule

def test_comment_module_methods():
    client = MagicMock()
    client._get.return_value = {"status": "ok", "comments": []}
    client._post.return_value = {"status": "ok"}
    
    comm = CommentModule(client)
    
    # list comments
    res = comm.list("123456")
    client._get.assert_called_with("/api/v1/media/123456/comments/", params=None)
    
    # replies
    comm.replies("123456", "987654")
    client._get.assert_called_with("/api/v1/media/123456/comments/987654/child_comments/", params=None)
    
    # add comment
    comm.add("123456", "Great post!", replied_to_comment_id="987654")
    client._post.assert_called_with(
        "/api/v1/media/123456/comment/",
        data={"comment_text": "Great post!", "replied_to_comment_id": "987654"}
    )
    
    # like & unlike
    comm.like("987654")
    client._post.assert_called_with("/api/v1/media/987654/comment_like/")
    
    comm.unlike("987654")
    client._post.assert_called_with("/api/v1/media/987654/comment_unlike/")
    
    # pin & unpin
    comm.pin("123456", "987654")
    client._post.assert_called_with("/api/v1/media/123456/comment/987654/pin/")
    
    comm.unpin("123456", "987654")
    client._post.assert_called_with("/api/v1/media/123456/comment/987654/unpin/")
    
    # delete
    comm.delete("123456", "987654")
    client._post.assert_called_with("/api/v1/media/123456/comment/987654/delete/")

def test_story_module_methods():
    client = MagicMock()
    client._get.return_value = {"status": "ok", "tray": []}
    client._post.return_value = {"status": "ok"}
    
    story = StoryModule(client)
    
    # user stories
    story.user_stories("112233")
    client._get.assert_called_with("/api/v1/feed/reels_media/", params={"reel_ids": "112233"})
    
    # highlights
    story.highlights("112233")
    client._get.assert_called_with("/api/v1/highlights/112233/highlights_tray/")
    
    # seen
    story.seen("story_7788", taken_at=1700000000)
    args, kwargs = client._post.call_args
    assert args[0] == "/api/v2/media/seen/"
    assert "story_7788" in kwargs["data"]["reels"]
    
    # like & unlike
    story.like("7788")
    client._post.assert_called_with("/api/v1/media/7788/like/", data={"media_id": "7788"})
    
    story.unlike("7788")
    client._post.assert_called_with("/api/v1/media/7788/unlike/", data={"media_id": "7788"})

def test_note_module_methods():
    client = MagicMock()
    client._get.return_value = {"status": "ok", "items": []}
    client._post.return_value = {"status": "ok"}
    
    note = NoteModule(client)
    
    # get notes
    note.get_notes()
    client._get.assert_called_with("/api/v1/notes/get_notes/")
    
    # create note
    note.create("Building headless IG SDK", audience=0)
    client._post.assert_called_with(
        "/api/v1/notes/create_note/",
        data={"text": "Building headless IG SDK", "audience": "0"}
    )
    
    # delete note
    note.delete("554433")
    client._post.assert_called_with("/api/v1/notes/delete_note/", data={"id": "554433"})

def test_media_extensions():
    client = MagicMock()
    client._get.return_value = {"status": "ok"}
    client._post.return_value = {"status": "ok"}
    
    media = MediaModule(client)
    
    # shortcode conversions
    code = "CGgDsi7JQdS"
    pk = media.pk_from_code(code)
    assert pk > 0
    assert media.code_from_pk(pk) == code
    
    # info
    media.info("12345")
    client._get.assert_called_with("/api/v1/media/12345/info/")
    
    # likers
    media.likers("12345")
    client._get.assert_called_with("/api/v1/media/12345/likers/")
    
    # user clips (Reels)
    media.user_clips("998877")
    client._post.assert_called_with("/api/v1/clips/user/", data={"target_user_id": "998877", "page_size": "12"})
    
    # save & unsave
    media.save("12345", collection_id="coll_1")
    client._post.assert_called_with("/api/v1/media/12345/save/", data={"added_collection_ids": "[coll_1]"})
    
    media.unsave("12345")
    client._post.assert_called_with("/api/v1/media/12345/unsave/")
    
    # archive & unarchive
    media.archive("12345")
    client._post.assert_called_with("/api/v1/media/12345/only_me/", data={"media_id": "12345"})
    
    media.unarchive("12345")
    client._post.assert_called_with("/api/v1/media/12345/undo_only_me/", data={"media_id": "12345"})

def test_devices_catalog():
    presets = list_presets()
    assert "iphone_15_pro" in presets
    assert "pixel_8_pro" in presets
    
    dev = get_device("iphone_15_pro")
    assert dev.model == "iPhone 15 Pro"
    assert dev.platform == "iOS"
    assert dev.capabilities == ""
    assert get_device("pixel_8_pro").capabilities == "3brTv10="

def test_session_storage(tmp_path):
    session = SessionStorage(session_token="test_tok_123", device_preset="iphone_15_pro")
    session.user_id = "998877"
    session.cookies = {"sessionid": "sess_abc"}
    
    filepath = str(tmp_path / "session.json")
    session.save_to_file(filepath)
    
    loaded = SessionStorage.load_from_file(filepath)
    assert loaded.session_token == "test_tok_123"
    assert loaded.user_id == "998877"
    assert loaded.cookies.get("sessionid") == "sess_abc"

def test_domain_types():
    user = UserSummary.from_dict({"user": {"pk": "123", "username": "alice", "is_verified": True}})
    assert user.pk == 123
    assert user.username == "alice"
    assert user.is_verified is True
    
    media = MediaItem.from_dict({"pk": 456, "id": "456_123", "code": "CGgDsi7JQdS", "caption": {"text": "Hello world"}})
    assert media.pk == 456
    assert media.code == "CGgDsi7JQdS"
    assert media.caption == "Hello world"

def test_close_friends_besties():
    client = MagicMock()
    client._post.return_value = {"status": "ok"}
    
    fr = FriendshipModule(client)
    fr.close_friend_add(123456)
    client._post.assert_called_with(
        "/api/v1/friendships/set_besties/",
        data={
            "source": "audience_manager",
            "module": "favorites_home_list",
            "add": "[123456]",
            "remove": "[]"
        }
    )
    
    fr.close_friend_remove(123456)
    client._post.assert_called_with(
        "/api/v1/friendships/set_besties/",
        data={
            "source": "audience_manager",
            "module": "favorites_home_list",
            "add": "[]",
            "remove": "[123456]"
        }
    )

def test_media_and_story_download_links():
    client = MagicMock()
    client._get.return_value = {
        "items": [{
            "pk": 111,
            "media_type": 2,
            "video_versions": [{"url": "https://cdn.example.com/video.mp4"}]
        }]
    }
    
    media = MediaModule(client)
    dl = media.download(111)
    assert dl["url"] == "https://cdn.example.com/video.mp4"
    assert dl["media_type"] == "video"
    assert dl["ext"] == "mp4"
    
    story = StoryModule(client)
    story_dl = story.download(111)
    assert story_dl["url"] == "https://cdn.example.com/video.mp4"
    assert story_dl["ext"] == "mp4"


def test_profile_pfp_pin_and_upload_photo(monkeypatch):
    from instagramflow import InstagramAPI
    calls = []

    class DummyResp:
        status_code = 200
        text = '{"status":"ok"}'
        def json(self):
            return {"status": "ok"}

    ig = InstagramAPI(api_key="ig_test", session_token="IGT:2:abc")
    monkeypatch.setattr(ig.signer, "sign_request", lambda **kw: {"headers": {"X-IG-App-ID": "936619743392459"}, "signed_body": "SIGNATURE.{}"})
    monkeypatch.setattr(ig._http, "post", lambda url, **kw: calls.append(url) or DummyResp())

    ig.user.change_profile_picture(b"\xff\xd8\xff\xe0test")
    ig.media.upload_photo(b"\xff\xd8\xff\xe0test", caption="hi")
    ig.media.pin_to_profile("123456")
    ig.media.unpin_from_profile("123456")

    assert any("/rupload_igphoto/" in u for u in calls)
    assert any("/accounts/change_profile_picture/" in u for u in calls)
    assert any("/media/configure/" in u for u in calls)
    assert any("/media/123456/pin_timeline_media/" in u for u in calls)
    assert any("/media/123456/unpin_timeline_media/" in u for u in calls)


def test_remote_signer_handles_402_quota_exceeded_and_get_quota(monkeypatch):
    from instagramflow import InstagramAPI, QuotaExceededError
    from instagramflow.remote_signer import RemoteSigner, SDK_VERSION

    class DummyResp:
        def __init__(self, status_code, data):
            self.status_code = status_code
            self._data = data
        def json(self):
            return self._data
        def raise_for_status(self):
            if self.status_code >= 400:
                raise RuntimeError(f"HTTP {self.status_code}")

    signer = RemoteSigner("https://sign.example.test", "ig_test_key")
    assert signer._client.headers["X-SDK-Version"] == SDK_VERSION

    monkeypatch.setattr(
        signer._client,
        "post",
        lambda url, json=None: DummyResp(
            402,
            {
                "error": "quota_exceeded",
                "plan": "free",
                "limit": 2500,
                "remaining": 0,
                "reset_at": "2027-01-01T00:00:00Z",
                "upgrade_url": "https://t.me/ig_private_api_bot?start=upgrade",
            },
        ),
    )
    with pytest.raises(QuotaExceededError) as exc_info:
        signer.sign_request("/api/v1/feed/timeline/", method="GET", platform="instagram")
    assert exc_info.value.plan == "free"
    assert exc_info.value.limit == 2500
    assert exc_info.value.remaining == 0
    assert "ig_private_api_bot" in (exc_info.value.upgrade_url or "")

    monkeypatch.setattr(
        signer._client,
        "get",
        lambda url: DummyResp(
            200,
            {"plan": "free", "limit": 2500, "remaining": 2495, "reset_at": "2027-01-01T00:00:00Z"},
        ),
    )
    ig = InstagramAPI(api_key="ig_test_key")
    monkeypatch.setattr(ig.signer, "_client", signer._client)
    quota = ig.get_quota()
    assert quota["plan"] == "free"
    assert quota["remaining"] == 2495
