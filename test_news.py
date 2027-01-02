import io
import json
import unittest
from unittest.mock import patch
from uuid import uuid4

import news

DAY = "2026-12-30"
STAMP = "Wed, 30 Dec 2026 00:05:00 +0530"
FEED = "https://example.org/rss"
BODY = ("The home team won the match in extra time after a late equaliser. "
        "Thousands of supporters celebrated in the stands after the final whistle.")


def item(path, title, stamp=STAMP):
    return (f"<item><title>{title}</title><link>https://example.org/{path}</link>"
            f"<pubDate>{stamp}</pubDate><description>Teaser only</description></item>")


def rss(*items):
    return ('<rss version="2.0"><channel>' + "".join(items) + "</channel></rss>").encode()


class NewsTests(unittest.TestCase):
    def test_ist_midnight(self):
        self.assertEqual(str(news.published_day("2026-12-30T18:29:59Z")), DAY)
        self.assertEqual(str(news.published_day("Wed, 30 Dec 2026 18:30:00 +0000")), "2026-12-31")
        self.assertIsNone(news.published_day("2026-12-30T23:00:00"))

    def setUp(self):
        self.cache = news.ROOT / f"test-news-{uuid4()}"
        self.addCleanup(lambda: self.cache.exists() and self.cache.rmdir())
        for suffix in (".json", ".tmp"):
            self.addCleanup((self.cache / (DAY + suffix)).unlink, missing_ok=True)
        self.enterContext(patch.object(news, "CACHE", self.cache))
        self.enterContext(patch.object(news, "configured_feeds", return_value=[("sports", FEED)]))
        self.output = self.enterContext(patch("sys.stdout", new_callable=io.StringIO))
        self.download = self.enterContext(patch.object(news, "download"))

    def test_filter_deduplicate_and_cache(self):
        self.download.side_effect = [
            rss(item("a", "Cup win"), item("a#top", "New title"),
                item("b", "CUP WIN!"), item("c", "Same text"),
                item("d", "No body"), item("e", "Missing", ""),
                item("f", "Invalid", "yesterday"), item("g", "Old", "2026-12-29")),
            f"<html><body><article><p>{BODY}</p></article></body></html>".encode(),
            f"<html><body><article><p>{BODY}</p></article></body></html>".encode(),
            b"<html><body></body></html>",
        ]
        expected = [dict(title="Cup win", headline="Cup win", topic="sports",
                         url="https://example.org/a", published_date=DAY, body=BODY)]
        self.assertEqual(news.fetch_news(DAY), expected)
        self.assertEqual(self.download.call_count, 4)
        path = self.cache / f"{DAY}.json"
        self.assertEqual(json.loads(path.read_text(encoding="utf-8")), expected)
        self.download.reset_mock()
        self.assertEqual(news.fetch_news(DAY), expected)
        self.download.assert_not_called()
        self.assertEqual(self.output.getvalue().count("WARNING"), 8)

    def test_counts_at_threshold(self):
        with patch.object(news, "collect", return_value=[{"topic": "sports"}] * 10):
            news.fetch_news(DAY)
        lines = self.output.getvalue().splitlines()
        self.assertIn("sports: 10", lines)
        for topic in ("current_affairs", "entertainment", "other"):
            self.assertIn(f"{topic}: 0 (WARNING: fewer than 10)", lines)

    def test_feed_failure_does_not_freeze_empty_cache(self):
        self.download.side_effect = TimeoutError()
        with patch("sys.stderr"), self.assertRaises(RuntimeError):
            news.fetch_news(DAY)
        self.assertFalse(self.cache.exists())

    def test_updated_only_is_not_publication(self):
        self.download.return_value = b"""<feed xmlns="http://www.w3.org/2005/Atom">
          <entry><title>Older news</title><link href="https://example.org/a"/>
          <updated>2026-12-30T12:00:00Z</updated></entry></feed>"""
        self.assertEqual(news.fetch_news(DAY), [])
        self.download.assert_called_once_with(FEED)
