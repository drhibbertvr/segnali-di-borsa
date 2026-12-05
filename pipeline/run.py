"""Aggiorna tutti i dati dell'app: prezzi, notizie, segnali, backtesting.

Uso:
    python pipeline/run.py            # dati reali (Yahoo Finance + feed RSS)
    python pipeline/run.py --demo     # dati finti, per provare l'interfaccia senza internet
"""
import argparse
import json
import math
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import news as newsmod  # noqa: E402
import signals  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config" / "universe.json"
OUT = ROOT / "docs" / "data"

STOCK_MARKETS = {"USA", "Italia", "Europa", "Asia"}
CURRENCY_BY_SUFFIX = {
    ".MI": "EUR", ".DE": "EUR", ".PA": "EUR", ".AS": "EUR", ".MC": "EUR", ".SW": "CHF",
    ".CO": "DKK", ".L": "GBp", ".T": "JPY", ".HK": "HKD", ".KS": "KRW", ".NS": "INR",
}


def currency(sym, market):
    if market == "Valute":
        return ""
    if sym.startswith("^"):
        return "pt"
    for suf, cur in CURRENCY_BY_SUFFIX.items():
        if sym.endswith(suf):
            return cur
    return "USD"


def safe_name(sym):
    return re.sub(r"[^A-Za-z0-9.-]", "_", sym)


def clean(x):
    """Rende i valori serializzabili in JSON (niente NaN)."""
    if isinstance(x, dict):
        return {k: clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [clean(v) for v in x]
    if isinstance(x, (float, np.floating)):
        return None if math.isnan(x) or math.isinf(x) else round(float(x), 6)
    if isinstance(x, np.integer):
        return int(x)
    if isinstance(x, np.bool_):
        return bool(x)
    return x


def load_universe():
    cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
    tickers = []
    for market, items in cfg["markets"].items():
        for t in items:
            tickers.append({**t, "market": market})
    return tickers, cfg["market_feeds"]


# ---------------------------------------------------------------- prezzi
def fetch_prices(symbols):
    import yfinance as yf

    data = yf.download(symbols, period="6y", interval="1d", group_by="ticker",
                       auto_adjust=True, threads=True, progress=False)
    out = {}
    for s in symbols:
        try:
            df = data[s] if len(symbols) > 1 else data
            df = df.dropna(subset=["Close"])
            if len(df) >= 210:
                out[s] = df[["Close", "Volume"]].copy()
        except KeyError:
            pass
    missing = [s for s in symbols if s not in out]
    if missing:
        print(f"  Prezzi non disponibili per: {', '.join(missing)}")
    return out


def fetch_earnings(symbols):
    import yfinance as yf

    def one(s):
        try:
            cal = yf.Ticker(s).calendar
            dates = cal.get("Earnings Date") if isinstance(cal, dict) else None
            if dates:
                return s, str(pd.Timestamp(dates[0]).date())
        except Exception:
            pass
        return s, None

    with ThreadPoolExecutor(8) as ex:
        return dict(ex.map(one, symbols))


# ---------------------------------------------------------------- demo
def demo_data(tickers):
    """Prezzi e notizie finti, solo per provare l'interfaccia."""
    rng = np.random.default_rng(42)
    idx = pd.bdate_range(end=pd.Timestamp.today().normalize(), periods=1500)
    prices = {}
    for t in tickers:
        drift = rng.normal(0.0003, 0.0004)
        vol = 0.035 if t["market"] == "Crypto" else 0.006 if t["market"] == "Valute" else 0.016
        regime = np.repeat(rng.normal(0, 0.0012, 15), 100)[:len(idx)]
        r = rng.normal(drift, vol, len(idx)) + regime
        close = 100 * np.exp(np.cumsum(r))
        prices[t["s"]] = pd.DataFrame({"Close": close, "Volume": rng.integers(1e5, 1e7, len(idx))}, index=idx)
    now = int(time.time())
    words = [("supera le attese sugli utili", .6), ("taglia le stime per il trimestre", -.6),
             ("upgrade degli analisti", .5), ("indagine dell'antitrust", -.5),
             ("nuovo accordo commerciale", .3), ("titolo stabile in attesa dei conti", 0)]
    news = {}
    for t in tickers:
        items = []
        for k in range(int(rng.integers(0, 7))):
            w, s = words[int(rng.integers(0, len(words)))]
            items.append({"id": f"{t['s']}{k}", "title": f"[DEMO] {t['n']}: {w}", "link": None,
                          "source": "Esempio", "ts": now - int(rng.integers(0, 6 * 86400)),
                          "sentiment": s, "impact": abs(s) >= .5})
        news[t["s"]] = items
    market_news = [n for v in news.values() for n in v][:60]
    return prices, news, market_news, {}


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", action="store_true", help="usa dati finti")
    ap.add_argument("--skip-news", action="store_true")
    args = ap.parse_args()

    tickers, feeds = load_universe()
    symbols = [t["s"] for t in tickers]
    t0 = time.time()

    if args.demo:
        prices, tnews, mnews, earnings = demo_data(tickers)
    else:
        print(f"Scarico i prezzi di {len(symbols)} strumenti…")
        prices = fetch_prices(symbols)
        if args.skip_news:
            tnews, mnews = {}, []
        else:
            print("Scarico le notizie…")
            tnews = newsmod.fetch_all_ticker_news(tickers)
            mnews = newsmod.fetch_market_news(feeds)
        print("Scarico le date delle trimestrali…")
        earnings = fetch_earnings([t["s"] for t in tickers if t["market"] in STOCK_MARKETS])

    (OUT / "tickers").mkdir(parents=True, exist_ok=True)
    summary = []
    for t in tickers:
        s = t["s"]
        if s not in prices:
            continue
        df = prices[s]
        items = tnews.get(s, [])
        ns = newsmod.news_score(items)
        res, ind, ts = signals.analyze(df, ns)
        bt = signals.backtest(ind, ts)
        c = ind["close"]

        def chg(n):
            return float(c.iloc[-1] / c.iloc[-1 - n] - 1) if len(c) > n else None

        row = {
            "s": s, "n": t["n"], "market": t["market"], "cur": currency(s, t["market"]),
            "file": safe_name(s), "price": float(c.iloc[-1]), "date": str(c.index[-1].date()),
            "chg1d": chg(1), "chg1w": chg(5), "chg1m": chg(21), "chg1y": chg(252),
            "spark": [round(float(v), 4) for v in c.iloc[-90:]],
            "earnings": earnings.get(s),
            **{k: res[k] for k in ("score", "tech_score", "news_score", "news_conf", "news_count",
                                   "signal", "prev_signal", "rsi")},
            "top_news": items[0]["title"] if items else None,
            "bt": {k: v for k, v in (bt or {}).items() if k != "equity"} or None,
        }
        summary.append(row)

        hist = ind.iloc[-260:]
        detail = {
            **row,
            "components": res["components"],
            "why": res["why"],
            "news": items,
            "backtest": bt,
            "history": {
                "d": [d.strftime("%Y-%m-%d") for d in hist.index],
                "close": hist["close"].round(4).tolist(),
                "sma50": hist["sma50"].round(4).tolist(),
                "sma200": hist["sma200"].round(4).tolist(),
                "bb_up": hist["bb_up"].round(4).tolist(),
                "bb_dn": hist["bb_dn"].round(4).tolist(),
                "rsi": hist["rsi"].round(1).tolist(),
                "macd_hist": hist["macd_hist"].round(5).tolist(),
                "score": ts.iloc[-260:].round(3).tolist(),
            },
        }
        (OUT / "tickers" / f"{safe_name(s)}.json").write_text(json.dumps(clean(detail), ensure_ascii=False), encoding="utf-8")

    # Statistiche aggregate del backtest
    bts = [r["bt"] for r in summary if r["bt"]]
    agg = None
    if bts:
        agg = {
            "n": len(bts),
            "beat_share": round(np.mean([b["strategy_return"] > b["buyhold_return"] for b in bts]), 3),
            "lower_dd_share": round(np.mean([b["strategy_maxdd"] > b["buyhold_maxdd"] for b in bts]), 3),
            "median_strategy_cagr": round(float(np.median([b["strategy_cagr"] or 0 for b in bts])), 4),
            "median_buyhold_cagr": round(float(np.median([b["buyhold_cagr"] or 0 for b in bts])), 4),
            "median_win_rate": round(float(np.median([b["win_rate"] for b in bts if b["win_rate"] is not None])), 3),
        }

    meta = {
        "updated": datetime.now(timezone.utc).isoformat(timespec="minutes"),
        "demo": args.demo,
        "count": len(summary),
        "markets": list(dict.fromkeys(t["market"] for t in tickers)),
        "thresholds": {"buy": signals.BUY_T, "strong": signals.STRONG_T, "sell": signals.SELL_T},
        "weights": {"tech": signals.TECH_W, "news": signals.NEWS_W},
        "backtest_summary": agg,
        "sources": ["Yahoo Finance (prezzi)", "Yahoo Finance RSS", "Google News RSS"] + [f["name"] for f in feeds],
    }
    (OUT / "summary.json").write_text(json.dumps(clean({"meta": meta, "tickers": summary}), ensure_ascii=False), encoding="utf-8")
    (OUT / "news.json").write_text(json.dumps(clean(mnews), ensure_ascii=False), encoding="utf-8")
    print(f"Fatto: {len(summary)} strumenti in {time.time() - t0:.0f}s → {OUT}")


if __name__ == "__main__":
    main()
