import csv
import io
import json
import re
import urllib.request
import zipfile
from pathlib import Path

DOSSIER_RAW = Path("data_raw")
FICHIER_GEOJSON = Path("docs/aveyron_communes.geojson")
FICHIER_ZIP_INSEE = DOSSIER_RAW / "base_cc_comparateur_csv.zip"
URL_INSEE = "https://www.insee.fr/fr/statistiques/fichier/2521169/base_cc_comparateur_csv.zip"

if not FICHIER_GEOJSON.exists():
    raise FileNotFoundError("docs/aveyron_communes.geojson introuvable.")

DOSSIER_RAW.mkdir(exist_ok=True)

if not FICHIER_ZIP_INSEE.exists():
    print("[1/3] Téléchargement de la base officielle INSEE (Comparateur de territoires)...")
    req = urllib.request.Request(URL_INSEE, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        FICHIER_ZIP_INSEE.write_bytes(r.read())
else:
    print("[1/3] Lecture du fichier INSEE déjà présent dans data_raw/...")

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

print("[2/3] Extraction des indicateurs INSEE pour les communes de l'Aveyron (12)...")
insee_12 = {}

with zipfile.ZipFile(FICHIER_ZIP_INSEE, "r") as zf:
    nom_csv = next(n for n in zf.namelist() if n.lower().endswith(".csv") and "meta" not in n.lower())
    with zf.open(nom_csv) as f_bin:
        texte = io.TextIOWrapper(f_bin, encoding="utf-8-sig", errors="replace")
        sample = texte.read(4096)
        texte.seek(0)
        delim = ";" if sample.count(";") > sample.count(",") else ","
        reader = csv.DictReader(texte, delimiter=delim)
        cols = reader.fieldnames or []

        # Détection automatique du millésime INSEE le plus récent
        pop_cols = sorted([c for c in cols if re.match(r"^P\d{2}_POP$", c)])
        col_pop_new = pop_cols[-1] if pop_cols else None
        col_pop_old = pop_cols[0] if len(pop_cols) >= 2 else None

        col_chom = sorted([c for c in cols if re.match(r"^P\d{2}_CHOMEUR$", c)])[-1:]
        col_act = sorted([c for c in cols if re.match(r"^P\d{2}_ACT1564$", c)])[-1:]
        col_med = sorted([c for c in cols if re.match(r"^MED\d{2}$", c)])[-1:]
        col_rp = sorted([c for c in cols if re.match(r"^P\d{2}_RP$", c)])[-1:]
        col_prop = sorted([c for c in cols if re.match(r"^P\d{2}_RP_PROP$", c)])[-1:]
        col_65p = sorted([c for c in cols if re.match(r"^P\d{2}_POP65P$", c)])[-1:]
        col_cs7 = sorted([c for c in cols if re.match(r"^C\d{2}_POP15P_CS7$", c)])[-1:]
        col_15p = sorted([c for c in cols if re.match(r"^C\d{2}_POP15P$", c)])[-1:]

        an_new = int(col_pop_new[1:3]) if col_pop_new else None
        an_old = int(col_pop_old[1:3]) if col_pop_old else None
        delta_an = (an_new - an_old) if (an_new and an_old and an_new > an_old) else 5

        for row in reader:
            code = (row.get("CODGEO") or "").strip().zfill(5)
            if not code.startswith("12"):
                continue

            pop_new = to_float(row.get(col_pop_new)) if col_pop_new else None
            pop_old = to_float(row.get(col_pop_old)) if col_pop_old else None
            evol_demo = None
            if pop_new and pop_old and pop_old > 0:
                evol_demo = round((((pop_new / pop_old) ** (1.0 / delta_an)) - 1.0) * 100.0, 2)

            chom = to_float(row.get(col_chom[0])) if col_chom else None
            act = to_float(row.get(col_act[0])) if col_act else None
            taux_chom = round((chom / act) * 100.0, 1) if (chom is not None and act and act > 0) else None

            # Part des retraités (CSP7 si présent, sinon part des 65 ans et plus)
            taux_ret = None
            if col_cs7 and col_15p:
                v_cs7, v_15p = to_float(row.get(col_cs7[0])), to_float(row.get(col_15p[0]))
                if v_cs7 is not None and v_15p and v_15p > 0:
                    taux_ret = round((v_cs7 / v_15p) * 100.0, 1)
            if taux_ret is None and col_65p and pop_new and pop_new > 0:
                v_65p = to_float(row.get(col_65p[0]))
                if v_65p is not None:
                    taux_ret = round((v_65p / pop_new) * 100.0, 1)

            med = to_float(row.get(col_med[0])) if col_med else None
            revenu_med = int(round(med)) if med is not None else None

            rp = to_float(row.get(col_rp[0])) if col_rp else None
            prop = to_float(row.get(col_prop[0])) if col_prop else None
            taux_prop = round((prop / rp) * 100.0, 1) if (prop is not None and rp and rp > 0) else None

            insee_12[code] = {
                "population": int(round(pop_new)) if pop_new is not None else None,
                "evol_demographique_pct": evol_demo,
                "taux_chomage_pct": taux_chom,
                "taux_retraites_pct": taux_ret,
                "revenu_median_eur": revenu_med,
                "taux_proprietaires_pct": taux_prop,
            }

print("[3/3] Fusion dans docs/aveyron_communes.geojson (données électorales intactes)...")
geo = json.loads(FICHIER_GEOJSON.read_text(encoding="utf-8"))
maj = 0

for feat in geo.get("features", []):
    p = feat.get("properties", {})
    code = str(p.get("code_commune", "")).strip().zfill(5)
    ind = insee_12.get(code)
    if not ind:
        continue
    if ind["population"] is not None:
        p["population"] = ind["population"]
    d2024 = p.setdefault("historique", {}).setdefault("2024", {})
    d2024["population"] = p.get("population")
    d2024["evol_demographique_pct"] = ind["evol_demographique_pct"]
    d2024["taux_chomage_pct"] = ind["taux_chomage_pct"]
    d2024["taux_retraites_pct"] = ind["taux_retraites_pct"]
    d2024["revenu_median_eur"] = ind["revenu_median_eur"]
    d2024["taux_proprietaires_pct"] = ind["taux_proprietaires_pct"]
    maj += 1

FICHIER_GEOJSON.write_text(json.dumps(geo, ensure_ascii=False), encoding="utf-8")
print(f"SUCCÈS : {maj} communes enrichies avec les indicateurs officiels INSEE.")
