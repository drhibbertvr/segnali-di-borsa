"""Indicatori tecnici, punteggio del segnale e backtesting."""
import numpy as np
import pandas as pd

BUY_T = 0.30        # sopra questo punteggio: COMPRA
STRONG_T = 0.55     # sopra questo: COMPRA FORTE
SELL_T = -0.30      # sotto questo: VENDI
EXIT_T = 0.0        # nel backtest si esce quando il punteggio tecnico scende sotto 0
COST = 0.001        # costo per operazione nel backtest (0,1%)
TECH_W, NEWS_W = 0.75, 0.25


def rsi(close, n=14):
    d = close.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    rs = up / dn.replace(0, np.nan)
    return (100 - 100 / (1 + rs)).fillna(50)


def indicators(df):
    """df con colonna Close (e opzionalmente Volume). Aggiunge gli indicatori."""
    c = df["Close"]
    out = pd.DataFrame(index=df.index)
    out["close"] = c
    out["sma20"] = c.rolling(20).mean()
    out["sma50"] = c.rolling(50).mean()
    out["sma200"] = c.rolling(200).mean()
    ema12, ema26 = c.ewm(span=12, adjust=False).mean(), c.ewm(span=26, adjust=False).mean()
    out["macd"] = ema12 - ema26
    out["macd_signal"] = out["macd"].ewm(span=9, adjust=False).mean()
    out["macd_hist"] = out["macd"] - out["macd_signal"]
    out["rsi"] = rsi(c)
    std20 = c.rolling(20).std()
    out["bb_up"], out["bb_dn"] = out["sma20"] + 2 * std20, out["sma20"] - 2 * std20
    ret = c.pct_change()
    out["vol"] = ret.rolling(252, min_periods=60).std()
    out["ret63"] = c / c.shift(63) - 1
    return out


def tech_components(ind):
    c = ind["close"]
    trend = (np.sign(c - ind["sma200"]) + np.sign(ind["sma50"] - ind["sma200"]) + np.sign(c - ind["sma50"])) / 3
    mom = (ind["ret63"] / (ind["vol"] * np.sqrt(63))).clip(-2, 2) / 2
    hstd = ind["macd_hist"].rolling(100, min_periods=30).std()
    macd = (ind["macd_hist"] / hstd).clip(-2, 2) / 2
    r = ind["rsi"]
    rsi_s = np.where(r > 70, -(r - 70) / 30, np.where(r < 30, (30 - r) / 30, (r - 50) / 50))
    rsi_s = pd.Series(rsi_s, index=ind.index).clip(-1, 1)
    comp = pd.DataFrame({"trend": trend, "momentum": mom, "macd": macd, "rsi": rsi_s})
    return comp


def tech_score(comp):
    return (0.35 * comp["trend"] + 0.25 * comp["momentum"] + 0.25 * comp["macd"] + 0.15 * comp["rsi"]).clip(-1, 1)


def label(score):
    if score >= STRONG_T:
        return "COMPRA FORTE"
    if score >= BUY_T:
        return "COMPRA"
    if score <= -STRONG_T:
        return "VENDI FORTE"
    if score <= SELL_T:
        return "VENDI"
    return "ATTENDI"


def explain(ind_last, comp_last, news):
    """Motivi leggibili del segnale, in italiano."""
    why = []
    c, s50, s200 = ind_last["close"], ind_last["sma50"], ind_last["sma200"]
    if pd.notna(s200):
        if c > s200 and s50 > s200:
            why.append(("+", "Trend di lungo periodo al rialzo (prezzo e media 50 sopra la media 200 giorni)"))
        elif c < s200 and s50 < s200:
            why.append(("-", "Trend di lungo periodo al ribasso (prezzo e media 50 sotto la media 200 giorni)"))
        else:
            why.append(("=", "Trend misto: il prezzo è vicino alle medie mobili di lungo periodo"))
    r = ind_last["rsi"]
    if r > 70:
        why.append(("-", f"RSI a {r:.0f}: titolo ipercomprato, rischio di correzione"))
    elif r < 30:
        why.append(("+", f"RSI a {r:.0f}: titolo ipervenduto, possibile rimbalzo"))
    else:
        why.append(("=", f"RSI a {r:.0f}: zona neutrale"))
    if comp_last["macd"] > 0.2:
        why.append(("+", "MACD positivo: lo slancio di breve sta migliorando"))
    elif comp_last["macd"] < -0.2:
        why.append(("-", "MACD negativo: lo slancio di breve sta peggiorando"))
    r63 = ind_last["ret63"]
    if pd.notna(r63):
        sign = "+" if comp_last["momentum"] > 0.15 else "-" if comp_last["momentum"] < -0.15 else "="
        why.append((sign, f"Rendimento ultimi 3 mesi: {r63 * 100:+.1f}%"))
    ns, conf, n = news
    if n == 0:
        why.append(("=", "Nessuna notizia recente trovata"))
    elif ns > 0.15:
        why.append(("+", f"Notizie della settimana prevalentemente positive ({n} articoli)"))
    elif ns < -0.15:
        why.append(("-", f"Notizie della settimana prevalentemente negative ({n} articoli)"))
    else:
        why.append(("=", f"Notizie della settimana neutre o contrastanti ({n} articoli)"))
    return [{"dir": d, "text": t} for d, t in why]


def backtest(ind, score, years=5):
    """Strategia: compra quando il punteggio tecnico supera BUY_T, esci quando scende sotto EXIT_T.

    Il segnale di oggi si applica dal giorno dopo (niente "sbirciate" nel futuro).
    Solo la parte tecnica: lo storico delle notizie non è disponibile gratis.
    """
    start = ind.index[-1] - pd.DateOffset(years=years)
    ind, score = ind[ind.index >= start], score[score.index >= start]
    if len(ind) < 120:
        return None
    pos = pd.Series(np.nan, index=score.index)
    pos[score >= BUY_T] = 1.0
    pos[score <= EXIT_T] = 0.0
    pos = pos.ffill().fillna(0.0)
    held = pos.shift(1).fillna(0.0)
    ret = ind["close"].pct_change().fillna(0.0)
    trades = held.diff().abs().fillna(0.0)
    strat = held * ret - trades * COST
    eq = (1 + strat).cumprod()
    bh = (1 + ret).cumprod()

    # singole operazioni chiuse
    entries = held.diff() == 1
    exits = held.diff() == -1
    trade_rets, entry_px = [], None
    closes = ind["close"]
    for i, d in enumerate(held.index):
        if entries.iloc[i]:
            entry_px = closes.iloc[i - 1]
        elif exits.iloc[i] and entry_px:
            trade_rets.append(closes.iloc[i - 1] / entry_px - 1)
            entry_px = None

    yrs = (ind.index[-1] - ind.index[0]).days / 365.25

    def cagr(series):
        return float(series.iloc[-1] ** (1 / yrs) - 1) if yrs > 0 and series.iloc[-1] > 0 else None

    def mdd(series):
        return float((series / series.cummax() - 1).min())

    weekly = pd.DataFrame({"s": eq, "b": bh}).resample("W").last().dropna()
    return {
        "years": round(yrs, 1),
        "strategy_return": round(float(eq.iloc[-1] - 1), 4),
        "buyhold_return": round(float(bh.iloc[-1] - 1), 4),
        "strategy_cagr": _r(cagr(eq)),
        "buyhold_cagr": _r(cagr(bh)),
        "strategy_maxdd": round(mdd(eq), 4),
        "buyhold_maxdd": round(mdd(bh), 4),
        "trades": len(trade_rets),
        "win_rate": round(float(np.mean([t > 0 for t in trade_rets])), 3) if trade_rets else None,
        "avg_trade": round(float(np.mean(trade_rets)), 4) if trade_rets else None,
        "exposure": round(float(held.mean()), 3),
        "equity": {
            "d": [d.strftime("%Y-%m-%d") for d in weekly.index],
            "s": [round(v, 4) for v in weekly["s"]],
            "b": [round(v, 4) for v in weekly["b"]],
        },
    }


def _r(x, n=4):
    return None if x is None else round(x, n)


def analyze(df, news):
    """Analisi completa di un titolo. df: storico prezzi giornaliero (Close)."""
    ind = indicators(df)
    comp = tech_components(ind).fillna(0.0)
    ts = tech_score(comp)
    last_ind, last_comp = ind.iloc[-1], comp.iloc[-1]
    t = float(ts.iloc[-1])
    ns, conf, n = news
    final = TECH_W * t + NEWS_W * ns * conf
    return {
        "score": round(final, 3),
        "tech_score": round(t, 3),
        "news_score": ns,
        "news_conf": conf,
        "news_count": n,
        "signal": label(final),
        "components": {k: round(float(v), 3) for k, v in last_comp.items()},
        "rsi": round(float(last_ind["rsi"]), 1),
        "why": explain(last_ind, last_comp, news),
        "prev_signal": label(float(TECH_W * ts.iloc[-6])) if len(ts) > 6 else None,
    }, ind, ts
