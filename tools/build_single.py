"""Crea un unico file HTML autonomo (app + dati) da aprire con doppio clic o condividere."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
D = ROOT / "docs"
out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "segnali.html"

files = {"data/summary.json": json.loads((D / "data/summary.json").read_text()),
         "data/news.json": json.loads((D / "data/news.json").read_text())}
for f in sorted((D / "data/tickers").glob("*.json")):
    files[f"data/tickers/{f.name}"] = json.loads(f.read_text())

bundle = json.dumps(files, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
shim = "window.__BUNDLE__=" + bundle + ";"
html = (D / "index.html").read_text()
html = html.replace('<link rel="icon" href="favicon.svg">\n', "")
html = html.replace('<link rel="stylesheet" href="style.css">', "<style>\n" + (D / "style.css").read_text() + "</style>")
html = html.replace('<script src="vendor/chart.umd.min.js"></script>',
                    "<script>" + (D / "vendor/chart.umd.min.js").read_text().replace("</script", "<\\/script") + "</script>")
html = html.replace('<script src="app.js"></script>', "<script>" + shim + "</script>\n<script>" + (D / "app.js").read_text() + "</script>")
out.write_text(html)
print(f"Scritto {out} ({out.stat().st_size / 1e6:.1f} MB)")
