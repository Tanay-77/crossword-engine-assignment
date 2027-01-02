"""Run python news.py YYYY-MM-DD to populate or read the daily news cache."""

import argparse
import json
import os
import re
import sys
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from http.client import HTTPException
from io import BytesIO
from pathlib import Path
from urllib.parse import urldefrag, urljoin, urlsplit
from urllib.request import Request, urlopen

import feedparser
import trafilatura
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
CACHE = ROOT / "data" / "news"
IST = timezone(timedelta(hours=5, minutes=30))
SECTIONS = {
    "sports": ["sports"],
    "entertainment": ["entertainment"],
    "current_affairs": ["political-pulse", "business", "technology"],
    "other": ["lifestyle"],
}


def configured_feeds():
    load_dotenv(ROOT / ".env")
    for topic, sections in SECTIONS.items():
        default = ",".join(f"https://indianexpress.com/section/{s}/feed/" for s in sections)
        for url in os.getenv("RSS_" + topic.upper(), default).split(","):
            if url.strip():
                yield topic, url.strip()


def download(url):
    if urlsplit(url).scheme not in ("http", "https"):
        raise ValueError("Expected HTTP or HTTPS")
    request = Request(url, headers={"User-Agent": "CrosswordNews/1.0"})
    with urlopen(request, timeout=15) as response:
        return response.read()


def published_day(value):
    """Use IST only when the publication timestamp specifies its timezone."""
    try:
        try:
            stamp = datetime.fromisoformat(value)
        except ValueError:
            stamp = parsedate_to_datetime(value)
        return stamp.astimezone(IST).date() if stamp.tzinfo else None
    except (TypeError, ValueError, OverflowError):
        return None


def normalize(text):
    return " ".join(re.findall(r"\w+", text.casefold()))


def collect(day, feeds):
    articles = []
    urls, titles, bodies = set(), set(), set()
    feeds_read = failures = 0
    for topic, feed_url in feeds:
        try:
            feed = feedparser.parse(BytesIO(download(feed_url)))
            if not feed.version or (feed.bozo and not feed.entries):
                raise ValueError("invalid feed")
        except (OSError, HTTPException, ValueError) as exc:
            print(f"Warning: {topic} feed failed ({exc})", file=sys.stderr)
            continue
        feeds_read += 1
        for item in feed.entries:
            if published_day(item.get("published", "")) != day:
                continue
            title = " ".join(item.get("title", "").split())
            if not title or not item.get("link"):
                continue
            url = urldefrag(urljoin(feed_url, item.link)).url
            key = normalize(title)
            if url in urls or key in titles:
                continue
            try:
                body = trafilatura.extract(download(url), include_comments=False,
                                           favor_precision=True)
            except (OSError, HTTPException, ValueError):
                failures += 1
                continue
            text = normalize(body or "")
            if not text or text == key or text in bodies:
                continue
            urls.add(url)
            titles.add(key)
            bodies.add(text)
            articles.append(dict(title=title, url=url, published_date=day.isoformat(),
                                 topic=topic, headline=title, body=body.strip()))
    if not feeds_read:
        raise RuntimeError("No readable RSS feeds. Check network and RSS settings.")
    if failures:
        print(f"Warning: {failures} article downloads failed", file=sys.stderr)
        if not articles:
            raise RuntimeError("No articles recovered. Day left uncached.")
    return articles


def fetch_news(day):
    """Return a day's articles, using the on-disk cache before any network I/O."""
    day = date.fromisoformat(day)
    path = CACHE / f"{day.isoformat()}.json"
    if path.exists():
        articles = json.loads(path.read_text(encoding="utf-8"))
    else:
        articles = collect(day, configured_feeds())
        CACHE.mkdir(parents=True, exist_ok=True)
        temp = path.with_suffix(".tmp")
        temp.write_text(json.dumps(articles, indent=2, ensure_ascii=False), encoding="utf-8")
        temp.replace(path)

    counts = Counter(a["topic"] for a in articles)
    for topic in SECTIONS:
        warning = " (WARNING: fewer than 10)" if counts[topic] < 10 else ""
        print(f"{topic}: {counts[topic]}{warning}")
    return articles


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("day", metavar="YYYY-MM-DD")
    try:
        fetch_news(parser.parse_args().day)
    except (ValueError, RuntimeError, OSError) as error:
        parser.error(str(error))
