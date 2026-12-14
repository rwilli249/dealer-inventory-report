"""Shared Playwright helpers."""
from __future__ import annotations

import time

CHALLENGE_TITLES = ("just a moment", "attention required", "access denied", "please wait")


class BlockedError(RuntimeError):
    """The site served a bot challenge or block page that did not clear on its own."""


def goto(page, url: str, timeout_s: int = 45) -> None:
    """Open url and wait until any Cloudflare-style interstitial has cleared by itself.

    We never try to solve a challenge. If it does not clear within timeout_s we raise
    BlockedError so the run log shows that dealer as blocked instead of reporting zeros.
    """
    page.goto(url, wait_until="domcontentloaded", timeout=timeout_s * 1000)
    deadline = time.time() + timeout_s
    while True:
        title = (page.title() or "").lower()
        if not any(t in title for t in CHALLENGE_TITLES):
            return
        if time.time() > deadline:
            raise BlockedError(f"{url} is still showing a bot check after {timeout_s}s ('{title}')")
        page.wait_for_timeout(1000)


def same_store(store: str | None, listed_at: str | None) -> bool:
    if not store:
        return True
    a = (store or "").replace("+", " ").strip().lower()
    b = (listed_at or "").replace("+", " ").strip().lower()
    return bool(b) and (a in b or b in a)
