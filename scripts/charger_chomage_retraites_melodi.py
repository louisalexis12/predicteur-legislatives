import json
import urllib.request
from pathlib import Path
import duckdb

RAW = Path("data_raw")
RAW.mkdir(exist_ok=True)
GEO_FILE = Path("docs/aveyron_communes.geojson")

if not GEO_FILE.exists():
    raise FileNotFoundError("docs/aveyron_communes.geojson introuvable.")

def telecharger_parquet_melodi(dataset_id, dest):
    if dest.exists() and dest.stat().st_size > 100000:
        return dest
    url = f"https://api.insee.fr/melodi/file/{dataset_id}/PARQUET"
    print(f"  -> Téléchargement Melodi ({dataset_id})...")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=120) as r:
        dest.write_bytes(r.read())
    return dest

p_emploi = telecharger_parquet_melodi("DS_RP_EMPLOI_LR_PRINC", RAW / "melodi_emploi.parquet")
p_pop = telecharger_parquet_melodi("DS_RP_POPULATION_PRINC", RAW / "melodi_pop.parquet")

con = duckdb.connect()

# --- 1. TAUX DE CHÔMAGE (DS_RP_EMPLOI_LR_PRINC) ---
print("[1/3] Calcul du taux de chômage par commune (Aveyron)...")
cols_emp = [r[0] for r in con.execute(f"DESCRIBE SELECT * FROM read_parquet('{p_emploi}')").fetchall()]
col_empsta = next((c for c in cols_emp if "EMPSTA" in c.upper()), None)
col_val_emp = next((c for c in cols_emp if "OBS_VALUE" in c.upper()), "OBS_VALUE")
col_sex_emp = next((c for c in cols_emp if c.upper() == "SEX"), None)
col_age_emp = next((c for c in cols_emp if c.upper() == "AGE"), None)

if not col_empsta:
    raise ValueError(f"Colonne statut d'emploi introuvable dans {cols_emp}")

# Dernière année disponible dans le fichier
max_an_emp = con.execute(f"SELECT MAX(CAST(TIME_PERIOD AS VARCHAR)) FROM read_parquet('{p_emploi}')").fetchone()[0]

# Filtres sur sexe total et âge 15-64 (ou total)
filtre_sex = f"AND CAST({col_sex_emp} AS VARCHAR) = '_T'" if col_sex_emp else ""
filtre_age = f"AND CAST({col_age_emp} AS VARCHAR) IN ('Y15T64', '_T')" if col_age_emp else ""

rows_emp = con.execute(f"""
SELECT
    CAST(GEO AS VARCHAR) AS code_commune,
    CAST({col_empsta} AS VARCHAR) AS statut,
    CAST({col_age_emp} AS VARCHAR) AS age,
    TRY_CAST({col_val_emp} AS DOUBLE) AS val
FROM read_parquet('{p_emploi}')
WHERE CAST(GEO_OBJECT AS VARCHAR) = 'COM'
  AND CAST(GEO AS VARCHAR) LIKE '12%'
  AND CAST(TIME_PERIOD AS VARCHAR) = '{max_an_emp}'
  {filtre_sex}
  {filtre_age}
  AND TRY_CAST({col_val_emp} AS DOUBLE) IS NOT NULL
""").fetchall()

# Regroupement par commune (priorité à Y15T64 si présent)
emp_com = {}
for code, statut, age, val in rows_emp:
    c5 = code.strip().zfill(5)
    emp_com.setdefault(c5, {}).setdefault(age, {})[statut] = val

chomage_12 = {}
for code, par_age in emp_com.items():
    d = par_age.get("Y15T64") or par_age.get("_T") or {}
    # Codes standards Melodi : 1 = Actifs ayant un emploi, 2 = Chômeurs, 1T2 = Actifs
    chom = d.get("2")
    actifs = d.get("1T2")
    if actifs is None and d.get("1") is not None and chom is not None:
        actifs = d["1"] + chom
    if chom is not None and actifs and actifs > 0:
        chomage_12[code] = round((chom / actifs) * 100.0, 1)

# --- 2. PART DES 65 ANS ET PLUS / RETRAITÉS (DS_RP_POPULATION_PRINC) ---
print("[2/3] Calcul de la part des 65 ans et plus par commune (Aveyron)...")
cols_pop = [r[0] for r in con.execute(f"DESCRIBE SELECT * FROM read_parquet('{p_pop}')").fetchall()]
col_val_pop = next((c for c in cols_pop if "OBS_VALUE" in c.upper()), "OBS_VALUE")
col_sex_pop = next((c for c in cols_pop if c.upper() == "SEX"), None)
col_pcs_pop = next((c for c in cols_pop if c.upper() in ("PCS", "CS", "SOC_PROF")), None)

max_an_pop = con.execute(f"SELECT MAX(CAST(TIME_PERIOD AS VARCHAR)) FROM read_parquet('{p_pop}')").fetchone()[0]
f_sex_p = f"AND CAST({col_sex_pop} AS VARCHAR) = '_T'" if col_sex_pop else ""
f_pcs_p = f"AND CAST({col_pcs_pop} AS VARCHAR) = '_T'" if col_pcs_pop else ""

rows_pop = con.execute(f"""
SELECT
    CAST(GEO AS VARCHAR) AS code_commune,
    CAST(AGE AS VARCHAR) AS age,
    TRY_CAST({col_val_pop} AS DOUBLE) AS val
FROM read_parquet('{p_pop}')
WHERE CAST(GEO_OBJECT AS VARCHAR) = 'COM'
  AND CAST(GEO AS VARCHAR) LIKE '12%'
  AND CAST(TIME_PERIOD AS VARCHAR) = '{max_an_pop}'
  {f_sex_p}
  {f_pcs_p}
  AND TRY_CAST({col_val_pop} AS DOUBLE) IS NOT NULL
""").fetchall()

pop_com = {}
for code, age, val in rows_pop:
    c5 = code.strip().zfill(5)
    pop_com.setdefault(c5, {})[age] = val

retraites_12 = {}
for code, d in pop_com.items():
    total = d.get("_T")
    if not total or total <= 0:
        continue
    # Somme des tranches 65 ans et plus (Y65T79 + Y_GE80, ou Y_GE65 si agrégé)
    if "Y_GE65" in d:
        p65 = d["Y_GE65"]
    else:
        p65 = sum(v for k, v in d.items() if k in ("Y65T79", "Y_GE80", "Y65T74", "Y75T89", "Y_GE90"))
    if p65 > 0:
        retraites_12[code] = round((p65 / total) * 100.0, 1)

# --- 3. INJECTION DANS docs/aveyron_communes.geojson ---
print("[3/3] Injection dans docs/aveyron_communes.geojson...")
geo = json.loads(GEO_FILE.read_text(encoding="utf-8"))
maj_chom, maj_ret = 0, 0

for feat in geo.get("features", []):
    p = feat.get("properties", {})
    code = str(p.get("code_commune", "")).strip().zfill(5)
    d24 = p.setdefault("historique", {}).setdefault("2024", {})
    if code in chomage_12:
        d24["taux_chomage_pct"] = chomage_12[code]
        maj_chom += 1
    if code in retraites_12:
        d24["taux_retraites_pct"] = retraites_12[code]
        maj_ret += 1

GEO_FILE.write_text(json.dumps(geo, ensure_ascii=False), encoding="utf-8")
rodez = next(x["properties"]["historique"]["2024"] for x in geo["features"] if x["properties"]["code_commune"] == "12202")
print(f"SUCCÈS : chômage ({max_an_emp}) sur {maj_chom} communes, 65+ ({max_an_pop}) sur {maj_ret} communes.")
print("Vérification Rodez (12202) :", {k: rodez.get(k) for k in ["population", "evol_demographique_pct", "taux_chomage_pct", "taux_retraites_pct", "revenu_median_eur", "taux_proprietaires_pct"]})
