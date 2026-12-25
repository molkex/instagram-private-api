"""Media upload, Reels publishing, post interaction, bookmark, and media download endpoints."""
from __future__ import annotations
import os
import httpx

_ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"

class MediaModule:
    """Operations on feed media, reels, and video clips."""

    def __init__(self, client):
        self._client = client

    @staticmethod
    def pk_from_code(code: str) -> int:
        """Convert Instagram shortcode (e.g. 'CGgDsi7JQdS') to numeric media ID."""
        pk = 0
        for ch in code:
            pk = pk * 64 + _ALPHABET.index(ch)
        return pk

    @staticmethod
    def code_from_pk(pk: int | str) -> str:
        """Convert numeric media ID to Instagram shortcode."""
        pk = int(pk)
        out = ""
        while pk:
            pk, rem = divmod(pk, 64)
            out = _ALPHABET[rem] + out
        return out or "A"

    def info(self, media_id: str | int) -> dict:
        """Retrieve complete metadata and telemetry details for a media item."""
        return self._client._get(f"/api/v1/media/{media_id}/info/")

    def likers(self, media_id: str | int) -> dict:
        """Fetch list of accounts that liked this media item."""
        return self._client._get(f"/api/v1/media/{media_id}/likers/")

    def user_clips(self, user_id: str | int, max_id: str | None = None) -> dict:
        """Retrieve user's dedicated Reels/Clips tab."""
        data = {"target_user_id": str(user_id), "page_size": "12"}
        if max_id:
            data["max_id"] = max_id
        return self._client._post("/api/v1/clips/user/", data=data)

    def like(self, media_id: str | int) -> dict:
        """Like a media item with companion telemetry."""
        return self._client._post(f"/api/v1/media/{media_id}/like/")

    def unlike(self, media_id: str | int) -> dict:
        """Unlike a media item."""
        return self._client._post(f"/api/v1/media/{media_id}/unlike/")

    def save(self, media_id: str | int, collection_id: str | None = None) -> dict:
        """Save media post or Reel to saved bookmarks / collection."""
        data = {}
        if collection_id:
            data["added_collection_ids"] = f"[{collection_id}]"
        return self._client._post(f"/api/v1/media/{media_id}/save/", data=data or None)

    def unsave(self, media_id: str | int) -> dict:
        """Remove media item from saved bookmarks."""
        return self._client._post(f"/api/v1/media/{media_id}/unsave/")

    def comment(self, media_id: str | int, text: str) -> dict:
        """Post a comment on a media item."""
        data = {"comment_text": text}
        return self._client._post(f"/api/v1/media/{media_id}/comment/", data=data)

    def download(self, media_id_or_code: str | int, output_path: str | None = None) -> dict:
        """
        Download photo, carousel item, or Reel in highest available CDN resolution.
        Accepts numeric media ID or shortcode URL segment (e.g. 'CGgDsi7JQdS').
        """
        if isinstance(media_id_or_code, str) and not media_id_or_code.isdigit():
            clean_code = media_id_or_code.rstrip("/").split("/")[-1]
            media_id = self.pk_from_code(clean_code)
        else:
            media_id = int(media_id_or_code)

        info = self.info(media_id)
        items = info.get("items", [])
        if not items:
            return {"error": "Media item not found or unavailable"}

        item = items[0]
        media_type = item.get("media_type", 1)  # 1 = photo, 2 = video, 8 = carousel

        cdn_url = None
        ext = "jpg"
        if media_type == 2 or "video_versions" in item:
            video_versions = item.get("video_versions", [])
            if video_versions:
                cdn_url = video_versions[0].get("url")
                ext = "mp4"

        if not cdn_url:
            image_candidates = item.get("image_versions2", {}).get("candidates", [])
            if image_candidates:
                cdn_url = image_candidates[0].get("url")
                ext = "jpg"

        if not cdn_url:
            return {"error": "No media CDN stream available"}

        result = {
            "media_id": str(media_id),
            "media_type": "video" if ext == "mp4" else "photo",
            "url": cdn_url,
            "ext": ext,
        }

        if output_path:
            target_path = output_path
            if os.path.isdir(target_path):
                target_path = os.path.join(target_path, f"{media_id}.{ext}")
            resp = httpx.get(cdn_url, timeout=30.0)
            if resp.status_code == 200:
                with open(target_path, "wb") as f:
                    f.write(resp.content)
                result["output_path"] = target_path
                result["bytes_downloaded"] = len(resp.content)

        return result

    def delete(self, media_id: str | int, media_type: str = "PHOTO") -> dict:
        """Delete an owned media post or clip."""
        data = {"media_id": str(media_id), "media_type": media_type}
        return self._client._post(f"/api/v1/media/{media_id}/delete/", data=data)

    def edit(self, media_id: str | int, caption: str) -> dict:
        """Update caption of an existing media item."""
        data = {"caption_text": caption}
        return self._client._post(f"/api/v1/media/{media_id}/edit_media/", data=data)

    def archive(self, media_id: str | int) -> dict:
        """Archive a media post (hide from profile)."""
        data = {"media_id": str(media_id)}
        return self._client._post(f"/api/v1/media/{media_id}/only_me/", data=data)

    def unarchive(self, media_id: str | int) -> dict:
        """Restore an archived media post back to profile."""
        data = {"media_id": str(media_id)}
        return self._client._post(f"/api/v1/media/{media_id}/undo_only_me/", data=data)

    def configure_timeline_photo(
        self,
        upload_id: str,
        caption: str = "",
        *,
        width: int = 1080,
        height: int = 1080,
    ) -> dict:
        """Publish uploaded photo to timeline."""
        data = {
            "upload_id": upload_id,
            "caption": caption,
            "source_type": "4",
            "edits": {"crop_original_size": [width, height], "crop_center": [0.0, 0.0], "crop_zoom": 1.0},
            "extra": {"source_width": width, "source_height": height},
        }
        return self._client._post("/api/v1/media/configure/", data=data, signed=True)

    def upload_photo(
        self,
        photo_path_or_bytes,
        caption: str = "",
        *,
        width: int = 1080,
        height: int = 1080,
    ) -> dict:
        """Upload a JPEG photo (file path or bytes) and publish it to the timeline."""
        upload_id = self._client._rupload_photo(photo_path_or_bytes)
        return self.configure_timeline_photo(upload_id, caption=caption, width=width, height=height)

    def upload_album(
        self,
        photos: list,
        caption: str = "",
        *,
        width: int = 1080,
        height: int = 1080,
    ) -> dict:
        """Upload and publish a photo carousel (2-10 items)."""
        import time as _time

        children = []
        for photo in photos:
            uid = self._client._rupload_photo(photo)
            children.append({
                "upload_id": uid,
                "source_type": "4",
                "edits": {"crop_original_size": [width, height], "crop_center": [0.0, 0.0], "crop_zoom": 1.0},
                "extra": {"source_width": width, "source_height": height},
            })
        data = {
            "caption": caption,
            "client_sidecar_id": str(int(_time.time() * 1000)),
            "children_metadata": children,
        }
        return self._client._post("/api/v1/media/configure_sidecar/", data=data, signed=True)

    def upload_photo_story(
        self,
        photo_path_or_bytes,
        *,
        width: int = 1080,
        height: int = 1920,
    ) -> dict:
        """Upload a JPEG photo and publish it to Stories."""
        import time as _time

        upload_id = self._client._rupload_photo(photo_path_or_bytes)
        now = int(_time.time())
        data = {
            "upload_id": upload_id,
            "source_type": "3",
            "configure_mode": "1",
            "caption": "",
            "client_shared_at": str(now - 5),
            "client_timestamp": str(now),
            "edits": {"crop_original_size": [width, height], "crop_center": [0.0, 0.0], "crop_zoom": 1.0},
            "extra": {"source_width": width, "source_height": height},
        }
        return self._client._post("/api/v1/media/configure_to_story/", data=data, signed=True)

    def upload_video(
        self,
        video_path_or_bytes,
        thumbnail_path_or_bytes,
        *,
        caption: str = "",
        width: int = 1080,
        height: int = 1920,
        duration: float = 10.0,
    ) -> dict:
        """Upload an MP4 video + JPEG thumbnail and publish to feed."""
        upload_id = self._client._rupload_video(
            video_path_or_bytes,
            width=width,
            height=height,
            duration_ms=int(duration * 1000),
        )
        self._client._rupload_photo(thumbnail_path_or_bytes, upload_id=upload_id)
        data = {
            "upload_id": upload_id,
            "caption": caption,
            "source_type": "4",
            "length": round(duration, 3),
            "clips": [{"length": round(duration, 3), "source_type": "4"}],
            "extra": {"source_width": width, "source_height": height},
            "audio_muted": False,
            "poster_frame_index": 0,
        }
        return self._client._post("/api/v1/media/configure/", data=data, signed=True, params={"video": "1"})

    def upload_reel(
        self,
        video_path_or_bytes,
        thumbnail_path_or_bytes,
        *,
        caption: str = "",
        width: int = 1080,
        height: int = 1920,
        duration: float = 10.0,
        share_to_feed: bool = True,
    ) -> dict:
        """Upload an MP4 video + JPEG cover and publish as a Reel (Clips)."""
        import uuid as _uuid

        upload_id = self._client._rupload_video(
            video_path_or_bytes,
            for_clips=True,
            width=width,
            height=height,
            duration_ms=int(duration * 1000),
        )
        self._client._rupload_photo(thumbnail_path_or_bytes, upload_id=upload_id)
        data = {
            "upload_id": upload_id,
            "caption": caption,
            "source_type": "4",
            "length": round(duration, 3),
            "clips": [{"length": round(duration, 3), "source_type": "4"}],
            "clips_share_preview_to_feed": "1" if share_to_feed else "0",
            "creation_logger_session_id": str(_uuid.uuid4()),
            "extra": {"source_width": width, "source_height": height},
            "filter_type": "0",
            "audio_muted": False,
            "poster_frame_index": 0,
        }
        return self._client._post("/api/v1/media/configure_to_clips/", data=data, signed=True, params={"video": "1"})

    def upload_video_story(
        self,
        video_path_or_bytes,
        thumbnail_path_or_bytes,
        *,
        width: int = 1080,
        height: int = 1920,
        duration: float = 10.0,
    ) -> dict:
        """Upload an MP4 video + JPEG thumbnail and publish to Stories."""
        import time as _time

        upload_id = self._client._rupload_video(
            video_path_or_bytes,
            for_story=True,
            width=width,
            height=height,
            duration_ms=int(duration * 1000),
        )
        self._client._rupload_photo(thumbnail_path_or_bytes, upload_id=upload_id)
        now = int(_time.time())
        data = {
            "upload_id": upload_id,
            "source_type": "4",
            "configure_mode": "2",
            "length": round(duration, 3),
            "clips": [{"length": round(duration, 3), "source_type": "4"}],
            "client_shared_at": str(now - 5),
            "client_timestamp": str(now),
            "extra": {"source_width": width, "source_height": height},
            "audio_muted": False,
            "poster_frame_index": 0,
        }
        return self._client._post("/api/v1/media/configure_to_story/", data=data, signed=True, params={"video": "1"})

    def pin_to_profile(self, media_id: str | int) -> dict:
        """Pin an owned post/reel to the top of the profile grid."""
        return self._client._post(
            f"/api/v1/media/{media_id}/pin_timeline_media/",
            data={"media_id": str(media_id)},
        )

    def unpin_from_profile(self, media_id: str | int) -> dict:
        """Unpin a post/reel from the top of the profile grid."""
        return self._client._post(
            f"/api/v1/media/{media_id}/unpin_timeline_media/",
            data={"media_id": str(media_id)},
        )
