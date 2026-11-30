import json
import urllib.request
from pathlib import Path
import duckdb

FICHIER_GEOJSON = Path("docs/aveyron_communes.geojson")
if not FICHIER_GEOJSON.exists():
    raise FileNotFoundError("docs/aveyron_communes.geojson introuvable.")

# Votre nomenclature exacte
GRILLE_BLOCS = {
    # Extrême gauche (rouge vif)
    "EXG": "extreme_gauche", "LO": "extreme_gauche", "LCR": "extreme_gauche", "NPA": "extreme_gauche",
    "LFI": "extreme_gauche", "FI": "extreme_gauche", "NUP": "extreme_gauche", "UG": "extreme_gauche",
    "NFP": "extreme_gauche", "PCF": "extreme_gauche", "COM": "extreme_gauche", "FG": "extreme_gauche",
    # Gauche (rose)
    "SOC": "gauche", "PS": "gauche", "DVG": "gauche", "ECO": "gauche",
    "VEC": "gauche", "EELV": "gauche", "RDG": "gauche", "PRG": "gauche", "RDG": "gauche",
    # Centre (orange)
    "ENS": "centre", "REM": "centre", "LREM": "centre", "MDM": "centre",
    "MODM": "centre", "HOR": "centre", "DVC": "centre", "UDI": "centre",
    "UDF": "centre", "CEN": "centre", "ALLI": "centre",
    # Droite (bleu)
    "LR": "droite", "UMP": "droite", "DVD": "droite", "DSV": "droite",
    "NC": "droite", "MPF": "droite", "MAJ": "droite", "DLF": "droite",
    # Extrême droite (bleu très foncé)
    "RN": "extreme_droite", "FN": "extreme_droite", "UXD": "extreme_droite",
    "REC": "extreme_droite", "EXD": "extreme_droite", "MNR": "extreme_droite",
}

print("[1/3] Récupération des liens Parquet officiels sur data.gouv.fr...")
api_url = "https://www.data.gouv.fr/api/1/datasets/donnees-des-elections-agregees/"
req = urllib.request.Request(api_url, headers={"User-Agent": "Mozilla/5.0"})
with urllib.request.urlopen(req, timeout=30) as r:
    meta = json.loads(r.read().decode("utf-8"))

url_gen = None
url_cand = None
for res in meta.get("resources", []):
    u = res.get("url") or ""
    titre = (res.get("title") or "").lower()
    if u.endswith(".parquet"):
        if "general" in u.lower() or "généraux" in titre or "generaux" in titre:
            url_gen = u
        elif "candidat" in u.lower() or "candidat" in titre:
            url_cand = u

if not url_gen or not url_cand:
    raise RuntimeError(f"Fichiers Parquet introuvables (gen={url_gen}, cand={url_cand}).")

con = duckdb.connect()
con.execute("INSTALL httpfs; LOAD httpfs;")

elections_cibles = ("2007_legi_t1", "2012_legi_t1", "2017_legi_t1")
in_clause = ", ".join(f"'{e}'" for e in elections_cibles)

print("[2/3] Extraction à distance pour le département 12 (2007, 2012, 2017)...")
# Participation et exprimés par commune
q_gen = f"""
SELECT
    id_election,
    LPAD(CAST(code_commune AS VARCHAR), 5, '0') AS code_commune,
    SUM(CAST(inscrits AS DOUBLE)) AS inscrits,
    SUM(CAST(votants AS DOUBLE)) AS votants,
    SUM(CAST(exprimes AS DOUBLE)) AS exprimes
FROM read_parquet('{url_gen}')
WHERE CAST(code_departement AS VARCHAR) IN ('12', '012')
  AND id_election IN ({in_clause})
GROUP BY id_election, LPAD(CAST(code_commune AS VARCHAR), 5, '0')
"""
rows_gen = con.execute(q_gen).fetchall()

gen_map = {}
for id_el, code_com, ins, vot, exp in rows_gen:
    an = id_el[:4]
    code_5 = code_com if code_com.startswith("12") else ("12" + code_com[-3:])
    part = round((vot / ins) * 100.0, 2) if ins and ins > 0 else 0.0
    gen_map[(an, code_5)] = {"participation_pct": part, "exprimes": exp or 0.0}

# Voix par candidat et par commune
q_cand = f"""
SELECT
    id_election,
    LPAD(CAST(code_commune AS VARCHAR), 5, '0') AS code_commune,
    COALESCE(CAST(prenom AS VARCHAR), '') AS prenom,
    COALESCE(CAST(nom AS VARCHAR), '') AS nom,
    UPPER(TRIM(COALESCE(CAST(nuance AS VARCHAR), 'DIV'))) AS nuance,
    SUM(CAST(voix AS DOUBLE)) AS voix
FROM read_parquet('{url_cand}')
WHERE CAST(code_departement AS VARCHAR) IN ('12', '012')
  AND id_election IN ({in_clause})
GROUP BY
    id_election,
    LPAD(CAST(code_commune AS VARCHAR), 5, '0'),
    COALESCE(CAST(prenom AS VARCHAR), ''),
    COALESCE(CAST(nom AS VARCHAR), ''),
    UPPER(TRIM(COALESCE(CAST(nuance AS VARCHAR), 'DIV')))
"""
rows_cand = con.execute(q_cand).fetchall()

cand_map = {}
for id_el, code_com, prenom, nom, nuance, voix in rows_cand:
    an = id_el[:4]
    code_5 = code_com if code_com.startswith("12") else ("12" + code_com[-3:])
    cand_map.setdefault((an, code_5), []).append((prenom.strip(), nom.strip(), nuance.strip(), voix or 0.0))

print("[3/3] Fusion dans docs/aveyron_communes.geojson (2022, 2024 et INSEE intacts)...")
geo = json.loads(FICHIER_GEOJSON.read_text(encoding="utf-8"))
comptes = {"2007": 0, "2012": 0, "2017": 0}

for feat in geo.get("features", []):
    p = feat.get("properties", {})
    code = str(p.get("code_commune", "")).strip().zfill(5)
    hist = p.setdefault("historique", {})

    for an in ("2007", "2012", "2017"):
        g = gen_map.get((an, code))
        cands = cand_map.get((an, code), [])
        if not g or not cands:
            continue

        exp = g["exprimes"]
        blocs = {
            "vote_extreme_gauche": 0.0,
            "vote_gauche": 0.0,
            "vote_centre": 0.0,
            "vote_droite": 0.0,
            "vote_extreme_droite": 0.0,
        }
        liste_cands = []
        for prenom, nom, nuance, voix in cands:
            pct = round((voix / exp) * 100.0, 2) if exp > 0 else 0.0
            b = GRILLE_BLOCS.get(nuance)
            if b:
                blocs[f"vote_{b}"] = round(blocs[f"vote_{b}"] + pct, 2)
            liste_cands.append({
                "nom": f"{prenom} {nom}".strip(),
                "etiquette": nuance or "DIV",
                "score_pct": pct,
            })

        liste_cands.sort(key=lambda x: x["score_pct"], reverse=True)
        hist[an] = {
            "participation_pct": g["participation_pct"],
            **blocs,
            "top3_candidats": liste_cands[:3],
        }
        comptes[an] += 1

FICHIER_GEOJSON.write_text(json.dumps(geo, ensure_ascii=False), encoding="utf-8")
print("SUCCÈS ! Communes ajoutées par année :", comptes)
