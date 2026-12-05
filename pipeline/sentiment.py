"""Sentiment delle notizie: VADER (inglese) + lessico finanziario inglese/italiano.

Gratuito e locale: nessuna API a pagamento. Restituisce un punteggio da -1 a +1
e un flag "alto impatto" per i titoli che parlano di eventi che muovono i prezzi.
"""
import re

from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

# Parole finanziarie in inglese (valori nella scala VADER, circa -4..+4)
FIN_EN = {
    "beat": 2.0, "beats": 2.0, "surge": 2.5, "surges": 2.5, "soar": 2.8, "soars": 2.8,
    "jump": 1.8, "jumps": 1.8, "rally": 2.0, "rallies": 2.0, "record": 1.5, "upgrade": 2.5,
    "upgraded": 2.5, "outperform": 2.0, "bullish": 2.5, "buyback": 1.8, "raises": 1.5,
    "raised": 1.2, "growth": 1.2, "profit": 1.5, "profits": 1.5, "gain": 1.5, "gains": 1.5,
    "rebound": 1.5, "rebounds": 1.5, "approval": 1.8, "approved": 1.8, "dividend": 1.0,
    "strong": 1.5, "tops": 1.5, "boost": 1.8, "boosts": 1.8, "expands": 1.0, "wins": 1.8,
    "miss": -2.0, "misses": -2.0, "plunge": -2.8, "plunges": -2.8, "tumble": -2.5,
    "tumbles": -2.5, "slump": -2.5, "slumps": -2.5, "sink": -2.0, "sinks": -2.0,
    "fall": -1.5, "falls": -1.5, "drop": -1.5, "drops": -1.5, "downgrade": -2.5,
    "downgraded": -2.5, "underperform": -2.0, "bearish": -2.5, "cut": -1.5, "cuts": -1.5,
    "lawsuit": -2.0, "probe": -1.8, "investigation": -1.8, "fraud": -3.0, "recall": -2.0,
    "layoffs": -1.8, "bankruptcy": -3.5, "default": -2.5, "warning": -1.8, "warns": -2.0,
    "weak": -1.5, "loss": -1.8, "losses": -1.8, "selloff": -2.2, "sell-off": -2.2,
    "fine": -1.0, "fined": -2.0, "slowdown": -1.5, "recession": -2.2, "tariffs": -1.2,
    "crash": -3.0, "halt": -1.8, "delay": -1.2, "delayed": -1.2, "lower": -0.8,
}

# Parole finanziarie in italiano (VADER non conosce l'italiano)
FIN_IT = {
    "rialzo": 2.0, "rialzi": 2.0, "balzo": 2.5, "vola": 2.5, "volano": 2.5, "corre": 1.8,
    "record": 1.5, "utile": 1.5, "utili": 1.5, "crescita": 1.5, "cresce": 1.5,
    "crescono": 1.5, "promosso": 2.0, "promozione": 1.8, "acquistare": 1.5, "buy": 1.5,
    "dividendo": 1.0, "cedola": 1.0, "positivo": 1.5, "positivi": 1.5, "sopra": 1.0,
    "batte": 2.0, "supera": 1.8, "migliora": 1.5, "rimbalzo": 1.5, "rimbalza": 1.5,
    "riacquisto": 1.5, "approvato": 1.5, "accordo": 1.0, "guadagna": 1.8, "guadagni": 1.8,
    "ottimismo": 2.0, "brillante": 2.0, "forte": 1.2, "aumenta": 1.0,
    "ribasso": -2.0, "ribassi": -2.0, "crollo": -3.0, "crolla": -3.0, "affonda": -2.8,
    "scivola": -1.8, "cala": -1.5, "calo": -1.5, "perdita": -2.0, "perdite": -2.0,
    "perde": -1.8, "bocciato": -2.0, "taglio": -1.5, "taglia": -1.5, "multa": -2.0,
    "indagine": -1.8, "inchiesta": -1.8, "sanzione": -2.0, "debole": -1.5, "deboli": -1.5,
    "sotto": -0.8, "allarme": -2.2, "crisi": -2.2, "recessione": -2.2, "dazi": -1.2,
    "licenziamenti": -1.8, "esuberi": -1.8, "fallimento": -3.5, "vendere": -1.5,
    "sell": -1.5, "negativo": -1.5, "negativi": -1.5, "peggiora": -1.5, "rosso": -1.2,
    "pessimismo": -2.0, "timori": -1.5, "paura": -1.8, "sospeso": -1.5,
}

# Eventi che tipicamente muovono il prezzo (alto impatto)
HIGH_IMPACT = re.compile(
    r"\b(earnings|quarterly results|guidance|outlook|upgrade|downgrade|acquisition|acquire|"
    r"merger|takeover|buyout|bid for|lawsuit|sec\b|fda|recall|bankrupt|ceo|cfo|resign|"
    r"buyback|dividend|layoffs|rate (cut|hike)|interest rates?|fed\b|ecb|inflation|cpi|"
    r"tariff|sanction|antitrust|investigation|probe|ipo|split|"
    r"trimestrale|conti|risultati|bilancio|utili|ricavi|acquisizione|fusione|opa\b|ops\b|"
    r"dividendo|cedola|amministratore delegato|dimission|indagine|inchiesta|multa|"
    r"tassi|bce|inflazione|dazi|aumento di capitale|rating|downgrade|upgrade)",
    re.IGNORECASE,
)

_analyzer = SentimentIntensityAnalyzer()
_analyzer.lexicon.update(FIN_EN)
_analyzer.lexicon.update(FIN_IT)


def score_text(text: str) -> float:
    """Punteggio da -1 (molto negativo) a +1 (molto positivo)."""
    if not text:
        return 0.0
    return round(_analyzer.polarity_scores(text)["compound"], 3)


def is_high_impact(text: str) -> bool:
    return bool(text and HIGH_IMPACT.search(text))
