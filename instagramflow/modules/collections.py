"""Saved collections & liked media endpoints."""
from __future__ import annotations

import json


class CollectionsModule:
    """Manage saved bookmark collections and liked feed."""

    def __init__(self, client):
        self._client = client

    def list(self) -> dict:
        """List saved collections."""
        return self._client._get(
            "/api/v1/collections/list/",
            params={"collection_types": '["ALL_MEDIA_AUTO_COLLECTION"]'},
        )

    def medias(self, collection_id: str | int, *, max_id: str | None = None) -> dict:
        """Fetch saved media items in a specific collection."""
        params = {"max_id": max_id} if max_id else None
        return self._client._get(f"/api/v1/feed/collection/{collection_id}/", params=params)

    def liked(self, *, max_id: str | None = None) -> dict:
        """Fetch media items liked by the current account."""
        params = {"max_id": max_id} if max_id else None
        return self._client._get("/api/v1/feed/liked/", params=params)

    def create(self, name: str, *, media_ids: list[str] | None = None) -> dict:
        """Create a new saved collection."""
        return self._client._post(
            "/api/v1/collections/create/",
            data={"name": name, "added_media_ids": json.dumps(media_ids or [])},
        )

    def delete(self, collection_id: str | int) -> dict:
        """Delete a saved collection."""
        return self._client._post(f"/api/v1/collections/{collection_id}/delete/", data={})
