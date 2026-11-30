import csv
import io
import json
import re
import urllib.request
import zipfile
from pathlib import Path
import duckdb

DOSSIER_RAW = Path("data_raw")
DOSSIER_RAW.mkdir(exist_ok=True)
FICHIER_GEOJSON = Path("docs/aveyron_communes.geojson")
FICHIER_ZIP_INSEE = DOSSIER_RAW / "base_cc_comparateur_csv.zip"
URL_INSEE = "https://www.insee.fr/fr/statistiques/fichier/2521169/base_cc_comparateur_csv.zip"

if not FICHIER_GEOJSON.exists():
    raise FileNotFoundError("docs/aveyron_communes.geojson introuvable.")

GRILLE_BLOCS = {
    "EXG": "extreme_gauche", "LO": "extreme_gauche", "LCR": "extreme_gauche", "NPA": "extreme_gauche",
    "LFI": "extreme_gauche", "FI": "extreme_gauche", "NUP": "extreme_gauche", "UG": "extreme_gauche",
    "NFP": "extreme_gauche", "PCF": "extreme_gauche", "COM": "extreme_gauche", "FG": "extreme_gauche",
    "SOC": "gauche", "PS": "gauche", "DVG": "gauche", "ECO": "gauche",
    "VEC": "gauche", "EELV": "gauche", "RDG": "gauche", "PRG": "gauche",
    "ENS": "centre", "REM": "centre", "LREM": "centre", "MDM": "centre",
    "MODM": "centre", "HOR": "centre", "DVC": "centre", "UDI": "centre",
    "UDF": "centre", "CEN": "centre", "ALLI": "centre",
    "LR": "droite", "UMP": "droite", "DVD": "droite", "DSV": "droite",
    "NC": "droite", "MPF": "droite", "MAJ": "droite", "DLF": "droite",
    "RN": "extreme_droite", "FN": "extreme_droite", "UXD": "extreme_droite",
    "REC": "extreme_droite", "EXD": "extreme_droite", "MNR": "extreme_droite",
}

geo = json.loads(FICHIER_GEOJSON.read_text(encoding="utf-8"))

# --- PARTIE 1 : HISTORIQUE 2007, 2012, 2017, 2022 (sans toucher à 2024) ---
print("[1/3] Chargement de 2007, 2012, 2017 et 2022 via Parquet officiel...")
api_url = "https://www.data.gouv.fr/api/1/datasets/donnees-des-elections-agregees/"
req = urllib.request.Request(api_url, headers={"User-Agent": "Mozilla/5.0"})
with urllib.request.urlopen(req, timeout=30) as r:
    meta = json.loads(r.read().decode("utf-8"))

url_gen = next((res["url"] for res in meta.get("resources", []) if (res.get("url") or "").endswith(".parquet") and ("general" in res["url"].lower() or "generaux" in (res.get("title") or "").lower() or "généraux" in (res.get("title") or "").lower())), None)
url_cand = next((res["url"] for res in meta.get("resources", []) if (res.get("url") or "").endswith(".parquet") and ("candidat" in res["url"].lower() or "candidat" in (res.get("title") or "").lower())), None)

con = duckdb.connect()
con.execute("INSTALL httpfs; LOAD httpfs;")
elections_cibles = ("2007_legi_t1", "2012_legi_t1", "2017_legi_t1", "2022_legi_t1")
in_clause = ", ".join(f"'{e}'" for e in elections_cibles)

rows_gen = con.execute(f"""
SELECT id_election, LPAD(CAST(code_commune AS VARCHAR), 5, '0'),
       SUM(CAST(inscrits AS DOUBLE)), SUM(CAST(votants AS DOUBLE)), SUM(CAST(exprimes AS DOUBLE))
FROM read_parquet('{url_gen}')
WHERE CAST(code_departement AS VARCHAR) IN ('12', '012') AND id_election IN ({in_clause})
GROUP BY 1, 2
""").fetchall()

gen_map = {}
for id_el, code_com, ins, vot, exp in rows_gen:
    an = id_el[:4]
    c5 = code_com if code_com.startswith("12") else ("12" + code_com[-3:])
    gen_map[(an, c5)] = {"participation_pct": round((vot / ins) * 100.0, 2) if ins else 0.0, "exprimes": exp or 0.0}

rows_cand = con.execute(f"""
SELECT id_election, LPAD(CAST(code_commune AS VARCHAR), 5, '0'),
       COALESCE(CAST(prenom AS VARCHAR), ''), COALESCE(CAST(nom AS VARCHAR), ''),
       UPPER(TRIM(COALESCE(CAST(nuance AS VARCHAR), 'DIV'))), SUM(CAST(voix AS DOUBLE))
FROM read_parquet('{url_cand}')
WHERE CAST(code_departement AS VARCHAR) IN ('12', '012') AND id_election IN ({in_clause})
GROUP BY 1, 2, 3, 4, 5
""").fetchall()

cand_map = {}
for id_el, code_com, prenom, nom, nuance, voix in rows_cand:
    an = id_el[:4]
    c5 = code_com if code_com.startswith("12") else ("12" + code_com[-3:])
    cand_map.setdefault((an, c5), []).append((prenom.strip(), nom.strip(), nuance.strip(), voix or 0.0))

comptes_el = {"2007": 0, "2012": 0, "2017": 0, "2022": 0}
for feat in geo.get("features", []):
    p = feat.get("properties", {})
    code = str(p.get("code_commune", "")).strip().zfill(5)
    hist = p.setdefault("historique", {})
    for an in ("2007", "2012", "2017", "2022"):
        g = gen_map.get((an, code))
        cands = cand_map.get((an, code), [])
        if not g or not cands:
            continue
        exp = g["exprimes"]
        blocs = {f"vote_{b}": 0.0 for b in ("extreme_gauche", "gauche", "centre", "droite", "extreme_droite")}
        liste = []
        for prenom, nom, nuance, voix in cands:
            pct = round((voix / exp) * 100.0, 2) if exp > 0 else 0.0
            b = GRILLE_BLOCS.get(nuance)
            if b:
                blocs[f"vote_{b}"] = round(blocs[f"vote_{b}"] + pct, 2)
            liste.append({"nom": f"{prenom} {nom}".strip(), "etiquette": nuance or "DIV", "score_pct": pct})
        liste.sort(key=lambda x: x["score_pct"], reverse=True)
        hist[an] = {"participation_pct": g["participation_pct"], **blocs, "top3_candidats": liste[:3]}
        comptes_el[an] += 1

print("   -> Communes électorales chargées :", comptes_el)

# --- PARTIE 2 : DONNÉES INSEE ---
print("[2/3] Téléchargement et lecture de la base INSEE...")
if not FICHIER_ZIP_INSEE.exists() or FICHIER_ZIP_INSEE.stat().st_size < 10000:
    req_insee = urllib.request.Request(URL_INSEE, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req_insee, timeout=60) as r:
        FICHIER_ZIP_INSEE.write_bytes(r.read())

def to_float(val):
    if val is None:
        return None
    txt = str(val).strip().replace(",", ".")
    if not txt or txt.lower() in {"s", "nd", "na", "nan"}:
        return None
    try:
        return float(txt)
    except ValueError:
        return None

insee_12 = {}
with zipfile.ZipFile(FICHIER_ZIP_INSEE, "r") as zf:
    nom_csv = next(n for n in zf.namelist() if n.lower().endswith(".csv") and "meta" not in n.lower())
    with zf.open(nom_csv) as f_bin:
        texte = io.TextIOWrapper(f_bin, encoding="utf-8-sig", errors="replace")
        sample = texte.read(4096)
        texte.seek(0)
        delim = ";" if sample.count(";") >= sample.count(",") else ","
        reader = csv.DictReader(texte, delimiter=delim)
        cols = reader.fieldnames or []

        def last_col(pattern):
            m = sorted([c for c in cols if re.match(pattern, c)])
            return m[-1] if m else None

        pop_cols = sorted([c for c in cols if re.match(r"^P\d{2}_POP$", c)])
        c_pop_new = pop_cols[-1] if pop_cols else None
        c_pop_old = pop_cols[0] if len(pop_cols) >= 2 else None
        c_chom = last_col(r"^P\d{2}_CHOMEUR$")
        c_act = last_col(r"^P\d{2}_ACT1564$")
        c_med = last_col(r"^MED\d{2}$")
        c_rp = last_col(r"^P\d{2}_RP$")
        c_prop = last_col(r"^P\d{2}_RP_PROP$")
        c_65p = last_col(r"^P\d{2}_POP65P$")
        c_cs7 = last_col(r"^C\d{2}_POP15P_CS7$")
        c_15p = last_col(r"^C\d{2}_POP15P$")

        print(f"   -> Colonnes INSEE détectées : pop={c_pop_new}/{c_pop_old}, chom={c_chom}/{c_act}, med={c_med}, prop={c_prop}/{c_rp}, 65p={c_65p}, cs7={c_cs7}")
        delta_an = (int(c_pop_new[1:3]) - int(c_pop_old[1:3])) if (c_pop_new and c_pop_old and c_pop_new != c_pop_old) else 5

        for row in reader:
            code = (row.get("CODGEO") or "").strip().zfill(5)
            if not code.startswith("12"):
                continue
            p_new = to_float(row.get(c_pop_new)) if c_pop_new else None
            p_old = to_float(row.get(c_pop_old)) if c_pop_old else None
            evol = round((((p_new / p_old) ** (1.0 / delta_an)) - 1.0) * 100.0, 2) if (p_new and p_old and p_old > 0) else None
            chom, act = (to_float(row.get(c_chom)) if c_chom else None), (to_float(row.get(c_act)) if c_act else None)
            t_chom = round((chom / act) * 100.0, 1) if (chom is not None and act and act > 0) else None
            t_ret = None
            if c_cs7 and c_15p:
                v7, v15 = to_float(row.get(c_cs7)), to_float(row.get(c_15p))
                if v7 is not None and v15 and v15 > 0:
                    t_ret = round((v7 / v15) * 100.0, 1)
            if t_ret is None and c_65p and p_new and p_new > 0:
                v65 = to_float(row.get(c_65p))
                if v65 is not None:
                    t_ret = round((v65 / p_new) * 100.0, 1)
            med = to_float(row.get(c_med)) if c_med else None
            rp, prop = (to_float(row.get(c_rp)) if c_rp else None), (to_float(row.get(c_prop)) if c_prop else None)
            t_prop = round((prop / rp) * 100.0, 1) if (prop is not None and rp and rp > 0) else None

            insee_12[code] = {
                "population": int(round(p_new)) if p_new is not None else None,
                "evol_demographique_pct": evol,
                "taux_chomage_pct": t_chom,
                "taux_retraites_pct": t_ret,
                "revenu_median_eur": int(round(med)) if med is not None else None,
                "taux_proprietaires_pct": t_prop,
            }

maj_insee = 0
for feat in geo.get("features", []):
    p = feat.get("properties", {})
    code = str(p.get("code_commune", "")).strip().zfill(5)
    ind = insee_12.get(code)
    if not ind:
        continue
    if ind["population"] is not None:
        p["population"] = ind["population"]
    d24 = p.setdefault("historique", {}).setdefault("2024", {})
    d24.update(ind)
    maj_insee += 1

FICHIER_GEOJSON.write_text(json.dumps(geo, ensure_ascii=False), encoding="utf-8")

# --- PARTIE 3 : BILAN SUR RODEZ (12202) ---
rodez = next(x["properties"] for x in geo["features"] if x["properties"]["code_commune"] == "12202")
print(f"[3/3] TERMINÉ ! {maj_insee} communes INSEE mises à jour.")
print("   -> Années présentes pour Rodez (12202) :", sorted(rodez["historique"].keys()))
print("   -> Indicateurs INSEE Rodez :", {k: rodez["historique"]["2024"].get(k) for k in ["population", "evol_demographique_pct", "taux_chomage_pct", "taux_retraites_pct", "revenu_median_eur", "taux_proprietaires_pct"]})
