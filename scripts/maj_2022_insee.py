import csv, io, json, re, urllib.request, zipfile
from pathlib import Path
import duckdb

RAW = Path("data_raw")
RAW.mkdir(exist_ok=True)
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

# 1. Ajout de 2022 via Parquet officiel
print("[1/2] Chargement de 2022...")
api = "https://www.data.gouv.fr/api/1/datasets/donnees-des-elections-agregees/"
meta = json.loads(urllib.request.urlopen(urllib.request.Request(api, headers={"User-Agent": "Mozilla/5.0"}), timeout=30).read().decode("utf-8"))
url_gen = next(r["url"] for r in meta["resources"] if r["url"].endswith(".parquet") and "general" in r["url"].lower())
url_cand = next(r["url"] for r in meta["resources"] if r["url"].endswith(".parquet") and "candidat" in r["url"].lower())

con = duckdb.connect()
con.execute("INSTALL httpfs; LOAD httpfs;")
gen_22 = {
    (c if c.startswith("12") else "12" + c[-3:]): (round(v / i * 100, 2) if i else 0.0, e or 0.0)
    for c, i, v, e in con.execute(f"SELECT LPAD(CAST(code_commune AS VARCHAR),5,'0'), SUM(CAST(inscrits AS DOUBLE)), SUM(CAST(votants AS DOUBLE)), SUM(CAST(exprimes AS DOUBLE)) FROM read_parquet('{url_gen}') WHERE CAST(code_departement AS VARCHAR) IN ('12','012') AND id_election='2022_legi_t1' GROUP BY 1").fetchall()
}
cand_22 = {}
for c, pr, nm, nu, vx in con.execute(f"SELECT LPAD(CAST(code_commune AS VARCHAR),5,'0'), COALESCE(CAST(prenom AS VARCHAR),''), COALESCE(CAST(nom AS VARCHAR),''), UPPER(TRIM(COALESCE(CAST(nuance AS VARCHAR),'DIV'))), SUM(CAST(voix AS DOUBLE)) FROM read_parquet('{url_cand}') WHERE CAST(code_departement AS VARCHAR) IN ('12','012') AND id_election='2022_legi_t1' GROUP BY 1,2,3,4").fetchall():
    c5 = c if c.startswith("12") else "12" + c[-3:]
    cand_22.setdefault(c5, []).append((pr.strip(), nm.strip(), nu.strip(), vx or 0.0))

nb_22 = 0
for feat in geo["features"]:
    code = str(feat["properties"]["code_commune"]).zfill(5)
    if code in gen_22 and code in cand_22:
        part, exp = gen_22[code]
        blocs = {f"vote_{b}": 0.0 for b in ("extreme_gauche", "gauche", "centre", "droite", "extreme_droite")}
        top = []
        for pr, nm, nu, vx in cand_22[code]:
            pct = round(vx / exp * 100, 2) if exp else 0.0
            if nu in BLOCS:
                blocs[f"vote_{BLOCS[nu]}
cat << 'EOF' > scripts/maj_2022_insee.py
import csv, io, json, re, urllib.request, zipfile
from pathlib import Path
import duckdb

RAW = Path("data_raw")
RAW.mkdir(exist_ok=True)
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

# 1. Ajout de 2022 via Parquet officiel
print("[1/2] Chargement de 2022...")
api = "https://www.data.gouv.fr/api/1/datasets/donnees-des-elections-agregees/"
meta = json.loads(urllib.request.urlopen(urllib.request.Request(api, headers={"User-Agent": "Mozilla/5.0"}), timeout=30).read().decode("utf-8"))
url_gen = next(r["url"] for r in meta["resources"] if r["url"].endswith(".parquet") and "general" in r["url"].lower())
url_cand = next(r["url"] for r in meta["resources"] if r["url"].endswith(".parquet") and "candidat" in r["url"].lower())

con = duckdb.connect()
con.execute("INSTALL httpfs; LOAD httpfs;")
gen_22 = {
    (c if c.startswith("12") else "12" + c[-3:]): (round(v / i * 100, 2) if i else 0.0, e or 0.0)
    for c, i, v, e in con.execute(f"SELECT LPAD(CAST(code_commune AS VARCHAR),5,'0'), SUM(CAST(inscrits AS DOUBLE)), SUM(CAST(votants AS DOUBLE)), SUM(CAST(exprimes AS DOUBLE)) FROM read_parquet('{url_gen}') WHERE CAST(code_departement AS VARCHAR) IN ('12','012') AND id_election='2022_legi_t1' GROUP BY 1").fetchall()
}
cand_22 = {}
for c, pr, nm, nu, vx in con.execute(f"SELECT LPAD(CAST(code_commune AS VARCHAR),5,'0'), COALESCE(CAST(prenom AS VARCHAR),''), COALESCE(CAST(nom AS VARCHAR),''), UPPER(TRIM(COALESCE(CAST(nuance AS VARCHAR),'DIV'))), SUM(CAST(voix AS DOUBLE)) FROM read_parquet('{url_cand}') WHERE CAST(code_departement AS VARCHAR) IN ('12','012') AND id_election='2022_legi_t1' GROUP BY 1,2,3,4").fetchall():
    c5 = c if c.startswith("12") else "12" + c[-3:]
    cand_22.setdefault(c5, []).append((pr.strip(), nm.strip(), nu.strip(), vx or 0.0))

nb_22 = 0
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
        feat["properties"].setdefault("historique", {})["2022"] = {"participation_pct": part, **blocs, "top3_candidats": top[:3]}
        nb_22 += 1
print(f"   -> 2022 ajouté sur {nb_22} communes.")

# 2. Ajout des indicateurs INSEE
print("[2/2] Chargement des indicateurs INSEE...")
zip_path = RAW / "base_cc_comparateur_csv.zip"
if not zip_path.exists() or zip_path.stat().st_size < 10000:
    req = urllib.request.Request("https://www.insee.fr/fr/statistiques/fichier/2521169/base_cc_comparateur_csv.zip", headers={"User-Agent": "Mozilla/5.0"})
    zip_path.write_bytes(urllib.request.urlopen(req, timeout=60).read())

def flt(v):
    try:
        return float(str(v).replace(",", ".").strip())
    except Exception:
        return None

insee = {}
with zipfile.ZipFile(zip_path) as zf:
    csv_name = next(n for n in zf.namelist() if n.lower().endswith(".csv") and "meta" not in n.lower())
    with zf.open(csv_name) as fb:
        txt = io.TextIOWrapper(fb, encoding="utf-8-sig", errors="replace")
        head = txt.readline()
        delim = ";" if head.count(";") >= head.count(",") else ","
        txt.seek(0)
        rd = csv.DictReader(txt, delimiter=delim)
        cols = rd.fieldnames or []
        last = lambda pat: (sorted([c for c in cols if re.match(pat, c)]) or [None])[-1]
        pops = sorted([c for c in cols if re.match(r"^P\d{2}_POP$", c)])
        c_pnew, c_pold = (pops[-1] if pops else None), (pops[0] if len(pops) > 1 else None)
        c_chom, c_act = last(r"^P\d{2}_CHOMEUR$"), last(r"^P\d{2}_ACT1564$")
        c_med, c_rp, c_prop = last(r"^MED\d{2}$"), last(r"^P\d{2}_RP$"), last(r"^P\d{2}_RP_PROP$")
        c_65p = last(r"^P\d{2}_POP65P$")
        delta = (int(c_pnew[1:3]) - int(c_pold[1:3])) if (c_pnew and c_pold and c_pnew != c_pold) else 5

        for row in rd:
            code = (row.get("CODGEO") or "").strip().zfill(5)
            if not code.startswith("12"):
                continue
            pn, po = flt(row.get(c_pnew)), flt(row.get(c_pold))
            ch, ac = flt(row.get(c_chom)), flt(row.get(c_act))
            md, rp, prp, p65 = flt(row.get(c_med)), flt(row.get(c_rp)), flt(row.get(c_prop)), flt(row.get(c_65p))
            insee[code] = {
                "population": int(round(pn)) if pn is not None else None,
                "evol_demographique_pct": round((((pn / po) ** (1 / delta)) - 1) * 100, 2) if (pn and po) else None,
                "taux_chomage_pct": round(ch / ac * 100, 1) if (ch is not None and ac) else None,
                "taux_retraites_pct": round(p65 / pn * 100, 1) if (p65 is not None and pn) else None,
                "revenu_median_eur": int(round(md)) if md is not None else None,
                "taux_proprietaires_pct": round(prp / rp * 100, 1) if (prp is not None and rp) else None,
            }

for feat in geo["features"]:
    p = feat["properties"]
    ind = insee.get(str(p["code_commune"]).zfill(5))
    if ind:
        if ind["population"] is not None:
            p["population"] = ind["population"]
        p.setdefault("historique", {}).setdefault("2024", {}).update(ind)

GEO_FILE.write_text(json.dumps(geo, ensure_ascii=False), encoding="utf-8")
rodez = next(x["properties"] for x in geo["features"] if x["properties"]["code_commune"] == "12202")
print("OK ! Années Rodez :", sorted(rodez["historique"].keys()))
print("OK ! INSEE Rodez  :", {k: rodez["historique"]["2024"].get(k) for k in ["population", "evol_demographique_pct", "taux_chomage_pct", "taux_retraites_pct", "revenu_median_eur", "taux_proprietaires_pct"]})
