"""Music / audio search and trending endpoints."""
from __future__ import annotations

import uuid


class MusicModule:
    """Browse and search Instagram Reels audio tracks."""

    def __init__(self, client):
        self._client = client

    def search(self, query: str) -> dict:
        """Search audio tracks by keyword."""
        return self._client._post(
            "/api/v1/music/search/",
            data={"query": query, "browse_session_id": str(uuid.uuid4())},
        )

    def trending(self) -> dict:
        """Fetch trending Reels audio tracks."""
        return self._client._post(
            "/api/v1/music/trending/",
            data={"browse_session_id": str(uuid.uuid4())},
        )

    def track_info(self, audio_cluster_id: str | int) -> dict:
        """Fetch metadata and reaction info for a specific audio cluster."""
        return self._client._post(
            "/api/v1/music/audio_reactions_info/",
            data={"audio_cluster_id": str(audio_cluster_id)},
        )
