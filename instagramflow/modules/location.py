"""Location search, info, and sections feed endpoints."""
from __future__ import annotations

import uuid


class LocationModule:
    """Operations on Instagram locations/venues."""

    def __init__(self, client):
        self._client = client

    def search(self, lat: float, lng: float, *, query: str = "") -> dict:
        """Search nearby venues by coordinates and optional query."""
        return self._client._get(
            "/api/v1/location_search/",
            params={
                "latitude": str(lat),
                "longitude": str(lng),
                "search_query": query,
                "rank_token": str(uuid.uuid4()),
            },
        )

    def info(self, location_id: str | int) -> dict:
        """Fetch metadata for a location ID."""
        return self._client._get(f"/api/v1/locations/{location_id}/location_info/")

    def feed(self, location_id: str | int, *, tab: str = "ranked", max_id: str | None = None) -> dict:
        """Fetch media sections posted at a location ('ranked' or 'recent')."""
        data = {"tab": tab}
        if max_id:
            data["max_id"] = max_id
        return self._client._post(f"/api/v1/locations/{location_id}/sections/", data=data)
