"""Search & discovery endpoints (users, hashtags, places, music, topsearch)."""
from __future__ import annotations

import uuid


class SearchModule:
    """Discovery search across Instagram users, hashtags, places, and audio."""

    def __init__(self, client):
        self._client = client

    def users(self, query: str, *, count: int = 30) -> dict:
        """Search Instagram user accounts."""
        return self._client._get("/api/v1/users/search/", params={"q": query, "count": str(count)})

    def hashtags(self, query: str) -> dict:
        """Search hashtags by keyword."""
        return self._client._get(
            "/api/v1/tags/search/",
            params={"q": query, "rank_token": str(uuid.uuid4())},
        )

    def places(self, query: str, *, lat: float | None = None, lng: float | None = None) -> dict:
        """Search places/locations."""
        params = {"query": query, "rank_token": str(uuid.uuid4())}
        if lat is not None and lng is not None:
            params["lat"] = str(lat)
            params["lng"] = str(lng)
        return self._client._get("/api/v1/fbsearch/places/", params=params)

    def music(self, query: str) -> dict:
        """Search audio/music tracks."""
        return self._client._get(
            "/api/v1/music/search/",
            params={"query": query, "browse_session_id": str(uuid.uuid4())},
        )

    def topsearch(self, query: str) -> dict:
        """Blended top search across users, hashtags, and places."""
        return self._client._get(
            "/api/v1/fbsearch/topsearch_flat/",
            params={
                "query": query,
                "context": "blended",
                "rank_token": str(uuid.uuid4()),
            },
        )
