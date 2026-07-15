from urllib.parse import quote

import feedparser
import httpx
from textblob import TextBlob

from src.core.exceptions import SentimentError
from src.database.repository import SentimentRepo

NEWS_RSS_URL = "https://news.google.com/rss/search?q={q}+football&hl=en&gl=US&ceid=US:en"

sentiment_repo = SentimentRepo()
_news_client: httpx.AsyncClient | None = None


async def _get_news_client() -> httpx.AsyncClient:
    global _news_client
    if _news_client is None:
        _news_client = httpx.AsyncClient(timeout=10.0, follow_redirects=True)
    return _news_client


async def fetch_sentiment(player_name: str, player_id: int, limit: int = 5) -> float:
    url = NEWS_RSS_URL.format(q=quote(player_name))
    try:
        client = await _get_news_client()
        r = await client.get(url)
        r.raise_for_status()
        feed = feedparser.parse(r.text)
    except Exception as e:
        raise SentimentError(f"Failed to fetch or parse RSS feed for {player_name}: {e}")

    total = 0.0
    count = 0
    for entry in feed.entries[:limit]:
        headline = entry.get("title", "")
        if not headline:
            continue
        try:
            blob = TextBlob(headline)
            polarity: float = blob.sentiment.polarity
        except Exception:
            polarity = 0.0
        sentiment_repo.save(player_id, "Google News", headline, polarity)
        total += polarity
        count += 1

    return total / count if count > 0 else 0.0
