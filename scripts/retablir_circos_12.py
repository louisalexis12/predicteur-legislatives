import json
import urllib.request
from pathlib import Path
import duckdb

GEO_FILE = Path("docs/aveyron_communes.geojson")
if not GEO_FILE.exists():
    raise FileNotFoundError("docs/aveyron_communes.geojson introuvable.")

print("[1/2] Récupération des rattachements officiels (Ministère de l'Intérieur)...")
api = "https://www.data.gouv.fr/api/1/datasets/donnees-des-elections-agregees/"
meta = json.loads(
    urllib.request.urlopen(
        urllib.request.Request(api, headers={"User-Agent": "Mozilla/5.0"}), timeout=30
    ).read().decode("utf-8")
)
url_gen = next(
    r["url"] for r in meta["resources"]
    if (r.get("url") or "").endswith(".parquet")
    and ("general" in r["url"].lower() or "generaux" in (r.get("title") or "").lower() or "généraux" in (r.get("title") or "").lower())
)

con = duckdb.connect()
con.execute("INSTALL httpfs; LOAD httpfs;")

# Détection automatique du nom exact de la colonne circonscription
cols = [r[0] for r in con.execute(f"DESCRIBE SELECT * FROM read_parquet('{url_gen}')").fetchall()]
col_circo = next((c for c in cols if "circo" in c.lower()), None)
if not col_circo:
    raise RuntimeError(f"Colonne circonscription introuvable dans {cols}")

rows = con.execute(f"""
SELECT
    LPAD(CAST(code_commune AS VARCHAR), 5, '0') AS code_commune,
    CAST({col_circo} AS VARCHAR) AS circo,
    id_election
FROM read_parquet('{url_gen}')
WHERE CAST(code_departement AS VARCHAR) IN ('12', '012')
  AND id_election IN ('2024_legi_t1', '2022_legi_t1')
  AND {col_circo} IS NOT NULL
ORDER BY id_election DESC
""").fetchall()

def norm_circo(val):
    digits = "".join(ch for ch in str(val) if ch.isdigit())
    if not digits:
        return None
    if len(digits) <= 2:
        return "12" + digits.zfill(2)
    return "12" + digits[-2:]

circo_map = {}
for code, circo, _ in rows:
    c5 = code if code.startswith("12") else ("12" + code[-3:])
    if c5 not in circo_map:
        nc = norm_circo(circo)
        if nc in ("1201", "1202", "1203"):
            circo_map[c5] = nc

print("[2/2] Injection de code_circo dans docs/aveyron_communes.geojson...")
geo = json.loads(GEO_FILE.read_text(encoding="utf-8"))
comptes = {"1201": 0, "1202": 0, "1203": 0, "manquant": 0}

for feat in geo.get("features", []):
    p = feat.get("properties", {})
    code = str(p.get("code_commune", "")).strip().zfill(5)
    c = circo_map.get(code)
    if c:
        p["code_circo"] = c
        comptes[c] += 1
    else:
        comptes["manquant"] += 1

GEO_FILE.write_text(json.dumps(geo, ensure_ascii=False), encoding="utf-8")

def check(code_insee):
    f = next((x["properties"] for x in geo["features"] if str(x["properties"].get("code_commune")).zfill(5) == code_insee), {})
    return f"{f.get('nom_commune')} -> {f.get('code_circo')}"

print("Répartition officielle :", comptes)
print("Contrôle :", check("12202"), "|", check("12300"), "|", check("12145"))
