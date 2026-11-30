import json
from pathlib import Path
import duckdb

GEO_FILE = Path("docs/aveyron_communes.geojson")
PARQUET_INSEE = Path("data_raw/insee_comparateur.parquet")

con = duckdb.connect()
rows = con.execute(f"""
SELECT
    CAST(GEO AS VARCHAR) AS code_commune,
    CAST(TAB_MEASURE AS VARCHAR) AS mesure,
    CAST(TIME_PERIOD AS VARCHAR) AS periode,
    TRY_CAST(OBS_VALUE AS DOUBLE) AS val
FROM read_parquet('{PARQUET_INSEE}')
WHERE CAST(GEO_OBJECT AS VARCHAR) = 'COM'
  AND CAST(GEO AS VARCHAR) LIKE '12%'
  AND TAB_MEASURE IN (
      'POP', 'MED_SL', 'PR_MD60',
      'DWELLINGS_OCS_DW_MAIN', 'DWELLINGS_OCS_DW_MAIN_TSH_100'
  )
  AND TRY_CAST(OBS_VALUE AS DOUBLE) IS NOT NULL
""").fetchall()

data_com = {}
for code, mes, per, val in rows:
    c5 = code.strip().zfill(5)
    data_com.setdefault(c5, {}).setdefault(mes, {})[per] = val

def latest(d_mes):
    if not d_mes:
        return None, None
    p = max(d_mes.keys())
    return p, d_mes[p]

insee_12 = {}
for code, mesures in data_com.items():
    # Population & évolution démographique (entre les 2 derniers recensements, ex: 2017 -> 2023)
    pops = sorted(mesures.get("POP", {}).items())
    pop_val = int(round(pops[-1][1])) if pops else None
    evol_val = None
    if len(pops) >= 2 and pops[-2][1] > 0:
        dt = int(pops[-1][0][:4]) - int(pops[-2][0][:4])
        if dt > 0:
            evol_val = round((((pops[-1][1] / pops[-2][1]) ** (1.0 / dt)) - 1.0) * 100.0, 2)

    # Revenu médian & taux de pauvreté
    _, med = latest(mesures.get("MED_SL"))
    _, pauv = latest(mesures.get("PR_MD60"))

    # Taux de propriétaires = Résidences principales propriétaires / Résidences principales
    rp_map = mesures.get("DWELLINGS_OCS_DW_MAIN", {})
    prop_map = mesures.get("DWELLINGS_OCS_DW_MAIN_TSH_100", {})
    annees_communes = sorted(set(rp_map.keys()) & set(prop_map.keys()))
    taux_prop = None
    if annees_communes:
        an_ref = annees_communes[-1]
        if rp_map[an_ref] > 0:
            taux_prop = round((prop_map[an_ref] / rp_map[an_ref]) * 100.0, 1)

    insee_12[code] = {
        "population": pop_val,
        "evol_demographique_pct": evol_val,
        "revenu_median_eur": int(round(med)) if med is not None else None,
        "taux_proprietaires_pct": taux_prop,
        "taux_pauvrete_pct": round(pauv, 1) if pauv is not None else None,
    }

geo = json.loads(GEO_FILE.read_text(encoding="utf-8"))
for feat in geo.get("features", []):
    p = feat.get("properties", {})
    code = str(p.get("code_commune", "")).strip().zfill(5)
    ind = insee_12.get(code)
    if not ind:
        continue
    if ind["population"] is not None:
        p["population"] = ind["population"]
    p.setdefault("historique", {}).setdefault("2024", {}).update(ind)

GEO_FILE.write_text(json.dumps(geo, ensure_ascii=False), encoding="utf-8")
rodez = next(x["properties"]["historique"]["2024"] for x in geo["features"] if x["properties"]["code_commune"] == "12202")
print("Vérification Rodez (12202) :", {k: rodez.get(k) for k in ["population", "evol_demographique_pct", "revenu_median_eur", "taux_proprietaires_pct", "taux_pauvrete_pct"]})
