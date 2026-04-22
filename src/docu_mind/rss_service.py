"""RSS feed parsing service."""

from __future__ import annotations

import logging
from dataclasses import dataclass

import feedparser

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class RssEntry:
    """A single parsed RSS/Atom entry."""

    title: str
    link: str
    summary: str


def parse_feed(feed_url: str) -> list[RssEntry]:
    """Fetch and parse an RSS/Atom feed, returning individual entries.

    Parameters
    ----------
    feed_url:
        The URL of the RSS or Atom feed.

    Returns
    -------
    list[RssEntry]
        Parsed entries from the feed.
    """

    logger.info("Parsing RSS feed: %s", feed_url)
    feed = feedparser.parse(feed_url)

    if feed.bozo and not feed.entries:
        logger.error("Failed to parse feed %s: %s", feed_url, feed.bozo_exception)
        return []

    entries: list[RssEntry] = []
    for entry in feed.entries:
        entries.append(
            RssEntry(
                title=entry.get("title", "Untitled"),
                link=entry.get("link", ""),
                summary=entry.get("summary", ""),
            )
        )

    logger.info("Found %d entries in feed %s", len(entries), feed_url)
    return entries
