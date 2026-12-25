"""Hashtag info, section feeds, and follow/unfollow endpoints."""
from __future__ import annotations

import json


class HashtagModule:
    """Operations on Instagram hashtags."""

    def __init__(self, client):
        self._client = client

    def info(self, name: str) -> dict:
        """Fetch hashtag metadata and media count."""
        clean = name.lstrip("#")
        return self._client._get(f"/api/v1/tags/{clean}/info/")

    def feed(self, name: str, *, tab: str = "recent", max_id: str | None = None) -> dict:
        """Fetch hashtag sections feed ('top' or 'recent')."""
        clean = name.lstrip("#")
        data = {
            "supported_tabs": json.dumps(["top", "recent"]),
            "tab": tab,
            "include_persistent": "true",
        }
        if max_id:
            data["max_id"] = max_id
        return self._client._post(f"/api/v1/tags/{clean}/sections/", data=data)

    def follow(self, name: str) -> dict:
        """Follow a hashtag."""
        clean = name.lstrip("#")
        return self._client._post(f"/api/v1/tags/follow/{clean}/", data={})

    def unfollow(self, name: str) -> dict:
        """Unfollow a hashtag."""
        clean = name.lstrip("#")
        return self._client._post(f"/api/v1/tags/unfollow/{clean}/", data={})
