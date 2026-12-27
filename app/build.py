"""Put the page, the engine, the fonts and the data into one file that also works offline: python app/build.py"""
import base64, csv, json
from pathlib import Path
A = Path(__file__).resolve().parent; R = A.parent
face = lambda fam, w, f: f'@font-face{{font-family:"{fam}";font-weight:{w};font-display:swap;src:url(data:font/woff2;base64,{base64.b64encode((A / "fonts" / f).read_bytes()).decode()}) format("woff2")}}'
fonts = "\n".join([face("Barlow", 400, "barlow-latin-400-normal.woff2"), face("Barlow", 600, "barlow-latin-600-normal.woff2"),
                   face("Barlow Condensed", 600, "barlow-condensed-latin-600-normal.woff2"), face("Barlow Condensed", 700, "barlow-condensed-latin-700-normal.woff2")])
num = lambda r: {k: (v if k in ("id", "name", "group", "method") else float(v)) for k, v in r.items()}
rows = lambda f: [num(r) for r in csv.DictReader(open(R / f))]
hist = [[int(v) for v in r[1:]] for r in list(csv.reader(open(R / "data/demand_history.csv")))[1:]]
data = dict(products=rows("data/products.csv"), history=[list(x) for x in zip(*hist)], curve=rows("results/curve.csv"), fair=json.loads((R / "results/fair_test.json").read_text()), auto=json.loads((R / "results/autopilot.json").read_text()))
html = (A / "page.html").read_text().replace("/*FONTS*/", fonts).replace("/*ENGINE*/", (A / "engine.js").read_text()).replace("/*DATA*/null", json.dumps(data, separators=(",", ":")))
(R / "index.html").write_text(html); print("index.html", len(html) // 1024, "KB")
