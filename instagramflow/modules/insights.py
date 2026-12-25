"""Account & media organic insights (business/creator accounts)."""
from __future__ import annotations


class InsightsModule:
    """Organic analytics for business and creator Instagram accounts."""

    def __init__(self, client):
        self._client = client

    def account(self) -> dict:
        """Fetch account-level organic insights."""
        return self._client._get(
            "/api/v1/insights/account_organic_insights/",
            params={"show_promotions_in_landing_page": "true", "first": "30"},
        )

    def media(self, media_id: str | int) -> dict:
        """Fetch post/reel organic insights."""
        return self._client._get(
            "/api/v1/insights/media_organic_insights/",
            params={"ig_sig_key_version": "4", "media_id": str(media_id)},
        )
