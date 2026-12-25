"""CLI helper for instagram-private-api (`instagramflow doctor`, `quota`, `sign-check`)."""
from __future__ import annotations

import argparse
import json
import os
import sys

import httpx

from . import __version__
from .remote_signer import DEFAULT_SIGN_URL, RemoteSigner


def _get_api_key(explicit: str | None) -> str:
    key = (explicit or os.environ.get("IG_API_KEY") or os.environ.get("IG_KEY") or "").strip()
    if not key:
        print(
            "Error: API key required. Set IG_API_KEY (or pass --api-key). "
            "Get a free key via /key in @ig_private_api_bot.",
            file=sys.stderr,
        )
        raise SystemExit(2)
    return key


def cmd_doctor(args: argparse.Namespace) -> int:
    sign_url = (args.sign_url or DEFAULT_SIGN_URL).rstrip("/")
    print(f"instagram-private-api v{__version__}")
    print(f"sign_url: {sign_url}")

    try:
        r = httpx.get(f"{sign_url}/health", timeout=8.0)
        print(f"health: HTTP {r.status_code} {r.text.strip()}")
    except Exception as exc:
        print(f"health: FAIL ({exc})", file=sys.stderr)
        return 1

    key = (args.api_key or os.environ.get("IG_API_KEY") or os.environ.get("IG_KEY") or "").strip()
    if not key:
        print("api_key: NOT SET (export IG_API_KEY=... from @ig_private_api_bot)")
        return 0

    with RemoteSigner(sign_url, key, device_preset=args.preset) as signer:
        quota = signer.get_quota()
        print("quota:", json.dumps(quota))
        signed = signer.sign_request(
            endpoint="/api/v1/feed/timeline/",
            method="GET",
            platform="instagram",
        )
        hdrs = signed.get("headers", {})
        print(
            f"sign_ok: app_id={hdrs.get('X-IG-App-ID')} "
            f"device_id={hdrs.get('X-IG-Device-ID')} "
            f"ua={hdrs.get('User-Agent', '')[:60]}..."
        )
    return 0


def cmd_quota(args: argparse.Namespace) -> int:
    key = _get_api_key(args.api_key)
    sign_url = (args.sign_url or DEFAULT_SIGN_URL).rstrip("/")
    with RemoteSigner(sign_url, key) as signer:
        print(json.dumps(signer.get_quota(), indent=2))
    return 0


def cmd_sign_check(args: argparse.Namespace) -> int:
    key = _get_api_key(args.api_key)
    sign_url = (args.sign_url or DEFAULT_SIGN_URL).rstrip("/")
    for platform, preset in (
        ("instagram", "pixel_8_pro"),
        ("instagram", "iphone_15_pro"),
        ("threads", "pixel_8_pro"),
    ):
        with RemoteSigner(sign_url, key, device_preset=preset) as signer:
            res = signer.sign_request(
                endpoint="/api/v1/feed/timeline/",
                method="GET",
                platform=platform,
            )
            hdrs = res.get("headers", {})
            print(
                f"{platform:9s} {preset:14s} -> "
                f"app_id={hdrs.get('X-IG-App-ID')} ua={hdrs.get('User-Agent')}"
            )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="instagramflow", description="Instagram & Threads Private API CLI")
    parser.add_argument("--api-key", default=None, help="Signing API key (or env IG_API_KEY)")
    parser.add_argument("--sign-url", default=None, help="Signing server URL (or env SIGN_URL)")
    parser.add_argument("--preset", default="pixel_8_pro", help="Device preset (default: pixel_8_pro)")

    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("doctor", help="Check signing server health, key quota, and IG signing")
    sub.add_parser("quota", help="Show plan and remaining monthly quota")
    sub.add_parser("sign-check", help="Verify Instagram Android, iOS, and Threads signing")

    args = parser.parse_args(argv)
    if args.command == "doctor":
        return cmd_doctor(args)
    if args.command == "quota":
        return cmd_quota(args)
    if args.command == "sign-check":
        return cmd_sign_check(args)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
