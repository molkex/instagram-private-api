"""instagram-private-api — Unofficial Instagram & Threads Private API SDK for Python."""
from .client import InstagramAPI
from .threads import ThreadsAPI
from .session import SessionStorage, extract_ds_user_id
from .devices import DEVICE_CATALOG, get_device, list_presets, DevicePreset
from .types import UserSummary, MediaItem, CommentItem, DirectThread, StoryItem
from .errors import (
    InstagramError,
    AuthError,
    ChallengeRequiredError,
    RateLimitError,
    QuotaExceededError,
    InvalidRequestError,
    ServerError,
)

__version__ = "2.1.0"

__all__ = [
    "InstagramAPI",
    "ThreadsAPI",
    "SessionStorage",
    "extract_ds_user_id",
    "DevicePreset",
    "DEVICE_CATALOG",
    "get_device",
    "list_presets",
    "UserSummary",
    "MediaItem",
    "CommentItem",
    "DirectThread",
    "StoryItem",
    "InstagramError",
    "AuthError",
    "ChallengeRequiredError",
    "RateLimitError",
    "QuotaExceededError",
    "InvalidRequestError",
    "ServerError",
]
