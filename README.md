# Segnali di Borsa

Web app personale che raccoglie prezzi e notizie da fonti gratuite e mostra segnali
informativi di acquisto/vendita su azioni (USA, Italia, Europa, Asia), ETF e indici,
crypto, materie prime e valute.

> ⚠️ I segnali sono calcolati automaticamente e **non sono consulenza finanziaria** né
> previsioni certe. Il backtest mostra il passato, non garantisce il futuro.
> L'app non esegue operazioni.

## Cosa fa

- **Prezzi**: 6 anni di storico giornaliero da Yahoo Finance (libreria `yfinance`, gratuita).
- **Notizie**: feed RSS gratuiti (Yahoo Finance, Google News, CNBC, MarketWatch, Investing.com,
  Il Sole 24 Ore, ANSA, Milano Finanza, Fed, BCE, CoinDesk, Cointelegraph).
- **Sentiment**: VADER + dizionario finanziario inglese/italiano, con peso doppio alle
  notizie ad alto impatto (conti, acquisizioni, upgrade/downgrade, indagini, tassi…).
- **Segnale**: 75% analisi tecnica (trend, momentum, MACD, RSI) + 25% notizie →
  COMPRA FORTE / COMPRA / ATTENDI / VENDI / VENDI FORTE, con i motivi spiegati.
- **Backtest** di 5 anni per ogni strumento, confrontato con "compra e tieni".
- **Watchlist** salvata nel browser, **trimestrali in arrivo**, **segnali cambiati**.

## Avviarla sul tuo computer

Serve Python 3.10 o più recente.

- **Windows**: doppio clic su `avvia.bat`
- **Mac/Linux**: `./avvia.sh`

Lo script installa le librerie, scarica i dati (2–5 minuti) e apre http://localhost:8000.

Per provare solo l'interfaccia con dati inventati: `python pipeline/run.py --demo`.

## Personalizzare

- Titoli analizzati: `config/universe.json` (simboli Yahoo Finance, es. `ENI.MI`, `SAP.DE`, `BTC-USD`).
- Soglie e pesi del segnale: in cima a `pipeline/signals.py`.

## Metterla online gratis (in futuro)

Il file `.github/workflows/update.yml` è già pronto: caricando il progetto su GitHub,
i dati si aggiornano da soli ogni ora nei giorni di borsa e la cartella `docs/` può essere
pubblicata con GitHub Pages (repository pubblico) o Cloudflare Pages (anche privato).

## Struttura

```
config/universe.json   elenco strumenti e feed di notizie
pipeline/run.py        scarica i dati e scrive docs/data/*.json
pipeline/news.py       raccolta notizie RSS
pipeline/sentiment.py  sentiment e notizie ad alto impatto
pipeline/signals.py    indicatori, punteggio, backtest
docs/                  la web app (HTML/CSS/JS statici)
```
