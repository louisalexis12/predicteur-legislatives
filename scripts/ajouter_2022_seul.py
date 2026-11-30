import json
import urllib.request
from pathlib import Path
import duckdb

GEO_FILE = Path("docs/aveyron_communes.geojson")
geo = json.loads(GEO_FILE.read_text(encoding="utf-8"))

BLOCS = {
    "EXG": "extreme_gauche", "LO": "extreme_gauche", "LCR": "extreme_gauche", "NPA": "extreme_gauche",
    "LFI": "extreme_gauche", "FI": "extreme_gauche", "NUP": "extreme_gauche", "UG": "extreme_gauche",
    "NFP": "extreme_gauche", "PCF": "extreme_gauche", "COM": "extreme_gauche", "FG": "extreme_gauche",
    "SOC": "gauche", "PS": "gauche", "DVG": "gauche", "ECO": "gauche", "VEC": "gauche", "EELV": "gauche", "RDG": "gauche", "PRG": "gauche",
    "ENS": "centre", "REM": "centre", "LREM": "centre", "MDM": "centre", "MODM": "centre", "HOR": "centre", "DVC": "centre", "UDI": "centre", "UDF": "centre", "CEN": "centre",
    "LR": "droite", "UMP": "droite", "DVD": "droite", "DSV": "droite", "NC": "droite",
    "RN": "extreme_droite", "FN": "extreme_droite", "UXD": "extreme_droite", "REC": "extreme_droite", "EXD": "extreme_droite",
}

print("Récupération de 2022 (1er tour) via Parquet officiel...")
api = "https://www.data.gouv.fr/api/1/datasets/donnees-des-elections-agregees/"
meta = json.loads(urllib.request.urlopen(urllib.request.Request(api, headers={"User-Agent": "Mozilla/5.0"}), timeout=30).read().decode("utf-8"))
url_gen = next(r["url"] for r in meta["resources"] if r["url"].endswith(".parquet") and ("general" in r["url"].lower() or "generaux" in (r.get("title") or "").lower() or "généraux" in (r.get("title") or "").lower()))
url_cand = next(r["url"] for r in meta["resources"] if r["url"].endswith(".parquet") and ("candidat" in r["url"].lower() or "candidat" in (r.get("title") or "").lower()))

con = duckdb.connect()
con.execute("INSTALL httpfs; LOAD httpfs;")

gen_22 = {
    (c if c.startswith("12") else "12" + c[-3:]): (round(v / i * 100, 2) if i else 0.0, e or 0.0)
    for c, i, v, e in con.execute(f"""
        SELECT LPAD(CAST(code_commune AS VARCHAR), 5, '0'),
               SUM(CAST(inscrits AS DOUBLE)), SUM(CAST(votants AS DOUBLE)), SUM(CAST(exprimes AS DOUBLE))
        FROM read_parquet('{url_gen}')
        WHERE CAST(code_departement AS VARCHAR) IN ('12', '012') AND id_election = '2022_legi_t1'
        GROUP BY 1
    """).fetchall()
}

cand_22 = {}
for c, pr, nm, nu, vx in con.execute(f"""
    SELECT LPAD(CAST(code_commune AS VARCHAR), 5, '0'),
           COALESCE(CAST(prenom AS VARCHAR), ''), COALESCE(CAST(nom AS VARCHAR), ''),
           UPPER(TRIM(COALESCE(CAST(nuance AS VARCHAR), 'DIV'))), SUM(CAST(voix AS DOUBLE))
    FROM read_parquet('{url_cand}')
    WHERE CAST(code_departement AS VARCHAR) IN ('12', '012') AND id_election = '2022_legi_t1'
    GROUP BY 1, 2, 3, 4
""").fetchall():
    c5 = c if c.startswith("12") else "12" + c[-3:]
    cand_22.setdefault(c5, []).append((pr.strip(), nm.strip(), nu.strip(), vx or 0.0))

nb = 0
for feat in geo["features"]:
    code = str(feat["properties"]["code_commune"]).zfill(5)
    if code in gen_22 and code in cand_22:
        part, exp = gen_22[code]
        blocs = {f"vote_{b}": 0.0 for b in ("extreme_gauche", "gauche", "centre", "droite", "extreme_droite")}
        top = []
        for pr, nm, nu, vx in cand_22[code]:
            pct = round(vx / exp * 100, 2) if exp else 0.0
            if nu in BLOCS:
                blocs[f"vote_{BLOCS[nu]}"] = round(blocs[f"vote_{BLOCS[nu]}"] + pct, 2)
            top.append({"nom": f"{pr} {nm}".strip(), "etiquette": nu, "score_pct": pct})
        top.sort(key=lambda x: x["score_pct"], reverse=True)
        feat["properties"].setdefault("historique", {})["2022"] = {
            "participation_pct": part,
            **blocs,
            "top3_candidats": top[:3],
        }
        nb += 1

GEO_FILE.write_text(json.dumps(geo, ensure_ascii=False), encoding="utf-8")
rodez = next(x["properties"] for x in geo["features"] if x["properties"]["code_commune"] == "12202")
print(f"SUCCÈS : 2022 ajouté sur {nb} communes.")
print("Années Rodez (12202) :", sorted(rodez["historique"].keys()))
