"""Raccolta notizie da fonti gratuite (feed RSS) e calcolo del sentiment."""
import calendar
import hashlib
import html
import re
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor

import feedparser

from sentiment import is_high_impact, score_text

UA = "Mozilla/5.0 (compatible; TradeSignals/1.0; personal research)"
TAG_RE = re.compile(r"<[^>]+>")


def _clean(text):
    return html.unescape(TAG_RE.sub("", text or "")).strip()


def _ts(entry):
    for key in ("published_parsed", "updated_parsed"):
        t = entry.get(key)
        if t:
            return int(calendar.timegm(t))
    return None


def fetch_feed(url, source=None, limit=40, max_age_days=10):
    """Scarica un feed RSS e restituisce le notizie con sentiment."""
    try:
        feed = feedparser.parse(url, agent=UA)
    except Exception:
        return []
    now = time.time()
    items = []
    for e in feed.entries[:limit]:
        title = _clean(e.get("title"))
        if not title:
            continue
        ts = _ts(e)
        if ts and now - ts > max_age_days * 86400:
            continue
        summary = _clean(e.get("summary"))[:300]
        src = source
        if not src:
            src_obj = e.get("source")
            src = (src_obj.get("title") if isinstance(src_obj, dict) else None) or feed.feed.get("title", "")
        # Google News aggiunge " - Fonte" in coda al titolo
        if "news.google.com" in url and " - " in title:
            title, _, gsrc = title.rpartition(" - ")
            src = gsrc or src
        text = f"{title}. {summary}" if summary and summary != title else title
        items.append({
            "id": hashlib.md5((e.get("link") or title).encode()).hexdigest()[:12],
            "title": title,
            "link": e.get("link"),
            "source": src,
            "ts": ts,
            "sentiment": score_text(text),
            "impact": is_high_impact(text),
        })
    return items


def ticker_feeds(t):
    """Fonti di notizie per un singolo titolo."""
    sym = urllib.parse.quote(t["s"])
    lang = t.get("lang", "en")
    q = urllib.parse.quote(f'"{t["q"]}"' if " " not in t["q"] else t["q"])
    if lang == "it":
        gn = f"https://news.google.com/rss/search?q={q}+when:7d&hl=it&gl=IT&ceid=IT:it"
    else:
        gn = f"https://news.google.com/rss/search?q={q}+when:7d&hl=en-US&gl=US&ceid=US:en"
    return [
        f"https://feeds.finance.yahoo.com/rss/2.0/headline?s={sym}&region=US&lang=en-US",
        gn,
    ]


def dedupe(items):
    seen, out = set(), []
    for it in sorted(items, key=lambda x: x.get("ts") or 0, reverse=True):
        key = re.sub(r"\W+", "", it["title"].lower())[:80]
        if key in seen:
            continue
        seen.add(key)
        out.append(it)
    return out


def fetch_ticker_news(t, limit=25):
    items = []
    for url in ticker_feeds(t):
        items += fetch_feed(url, limit=limit)
    return dedupe(items)[:limit]


def fetch_all_ticker_news(tickers, workers=8):
    with ThreadPoolExecutor(workers) as ex:
        results = list(ex.map(fetch_ticker_news, tickers))
    return {t["s"]: r for t, r in zip(tickers, results)}


def fetch_market_news(feeds, workers=8):
    with ThreadPoolExecutor(workers) as ex:
        results = list(ex.map(lambda f: fetch_feed(f["url"], source=None, limit=30), feeds))
    items = []
    for f, r in zip(feeds, results):
        for it in r:
            it["source"] = it["source"] or f["name"]
            it["feed"] = f["name"]
        items += r
    return dedupe(items)[:150]


def news_score(items, half_life_days=2.0):
    """Sentiment medio pesato: notizie recenti e ad alto impatto pesano di più.

    Restituisce (punteggio -1..+1, confidenza 0..1, numero notizie usate).
    """
    now = time.time()
    num = den = 0.0
    n = 0
    for it in items:
        age_days = (now - it["ts"]) / 86400 if it.get("ts") else 3.0
        if age_days > 7:
            continue
        w = 0.5 ** (age_days / half_life_days)
        if it.get("impact"):
            w *= 2.0
        num += w * it["sentiment"]
        den += w
        n += 1
    if den == 0:
        return 0.0, 0.0, 0
    confidence = min(1.0, n / 8.0)
    return round(num / den, 3), round(confidence, 2), n
