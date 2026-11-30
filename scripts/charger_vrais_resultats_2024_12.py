import csv
import json
import re
import urllib.request
from pathlib import Path

DOSSIER_RAW = Path("data_raw")
DOSSIER_DOCS = Path("docs")
DOSSIER_RAW.mkdir(exist_ok=True)
DOSSIER_DOCS.mkdir(exist_ok=True)

FICHIER_CSV_2024 = DOSSIER_RAW / "legislatives_2024_t1_communes.csv"
FICHIER_CONTOURS = DOSSIER_RAW / "communes_12.geojson"
FICHIER_SORTIE = DOSSIER_DOCS / "aveyron_communes.geojson"

# Votre nomenclature exacte
GRILLE_BLOCS = {
    # Extrême gauche (rouge vif)
    "EXG": "extreme_gauche", "LO": "extreme_gauche", "NPA": "extreme_gauche",
    "LFI": "extreme_gauche", "FI": "extreme_gauche", "NUP": "extreme_gauche",
    "UG": "extreme_gauche", "NFP": "extreme_gauche", "PCF": "extreme_gauche",
    "COM": "extreme_gauche", "FG": "extreme_gauche",
    # Gauche (rose)
    "SOC": "gauche", "PS": "gauche", "DVG": "gauche", "ECO": "gauche",
    "VEC": "gauche", "EELV": "gauche", "RDG": "gauche", "PRG": "gauche",
    # Centre (orange)
    "ENS": "centre", "REM": "centre", "LREM": "centre", "MDM": "centre",
    "MODM": "centre", "HOR": "centre", "DVC": "centre", "UDI": "centre",
    "UDF": "centre", "CEN": "centre",
    # Droite (bleu)
    "LR": "droite", "UMP": "droite", "DVD": "droite", "DSV": "droite",
    # Extrême droite (bleu très foncé)
    "RN": "extreme_droite", "FN": "extreme_droite", "UXD": "extreme_droite",
    "REC": "extreme_droite", "EXD": "extreme_droite",
}

def parse_pct(val):
    if not val:
        return 0.0
    txt = str(val).replace("%", "").replace(",", ".").strip()
    try:
        return round(float(txt), 2)
    except ValueError:
        return 0.0

# 1. Télécharger les contours communaux officiels (département 12) si absent
if not FICHIER_CONTOURS.exists():
    print("[1/3] Téléchargement des contours communaux de l'Aveyron (geo.api.gouv.fr)...")
    url_geo = "https://geo.api.gouv.fr/communes?codeDepartement=12&fields=nom,code,population&format=geojson&geometry=contour"
    req = urllib.request.Request(url_geo, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        FICHIER_CONTOURS.write_bytes(r.read())

# 2. Télécharger le CSV officiel du Ministère de l'Intérieur (Législatives 2024 T1 par commune)
if not FICHIER_CSV_2024.exists():
    print("[2/3] Recherche et téléchargement du fichier officiel 2024 sur data.gouv.fr (~70 Mo)...")
    api_url = "https://www.data.gouv.fr/api/1/datasets/elections-legislatives-des-30-juin-et-7-juillet-2024-resultats-definitifs-du-1er-tour/"
    req = urllib.request.Request(api_url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        meta = json.loads(r.read().decode("utf-8"))
    url_csv = None
    for res in meta.get("resources", []):
        titre = (res.get("title") or "").lower()
        u = res.get("url") or ""
        if "commune" in titre and (u.endswith(".csv") or (res.get("format") or "").lower() == "csv"):
            url_csv = u
            break
    if not url_csv:
        raise RuntimeError("Impossible de trouver le CSV par commune sur data.gouv.fr.")
    print("      -> Téléchargement :", url_csv)
    req_dl = urllib.request.Request(url_csv, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req_dl, timeout=120) as r_dl:
        FICHIER_CSV_2024.write_bytes(r_dl.read())

# 3. Lecture et extraction exacte pour le département 12
print("[3/3] Extraction des résultats officiels 2024 pour les communes de l'Aveyron...")
resultats_12 = {}

with open(FICHIER_CSV_2024, "r", encoding="utf-8-sig", errors="replace") as f:
    sample = f.read(2048)
    f.seek(0)
    delim = ";" if sample.count(";") > sample.count(",") else ","
    reader = csv.DictReader(f, delimiter=delim)

    for row in reader:
        dep = (row.get("Code département") or row.get("Code du département") or "").strip().zfill(2)
        if dep != "12":
            continue

        code_com_brut = (row.get("Code commune") or row.get("Code de la commune") or "").strip()
        code_com = code_com_brut.zfill(5) if len(code_com_brut) >= 4 else ("12" + code_com_brut.zfill(3))

        circo_brut = (row.get("Code circonscription législative") or row.get("Code de la circonscription") or "").strip()
        chiffres_circo = re.sub(r"\D", "", circo_brut)
        circo = chiffres_circo.zfill(4) if len(chiffres_circo) >= 3 else ("12" + chiffres_circo.zfill(2))

        participation = parse_pct(row.get("% Votants") or row.get("% Vot/Ins"))
        inscrits = int(float((row.get("Inscrits") or "0").replace(",", ".") or 0))
        votants = int(float((row.get("Votants") or "0").replace(",", ".") or 0))

        blocs = {
            "vote_extreme_gauche": 0.0,
            "vote_gauche": 0.0,
            "vote_centre": 0.0,
            "vote_droite": 0.0,
            "vote_extreme_droite": 0.0,
        }
        candidats = []

        # Parcours dynamique de tous les candidats présents sur la ligne (1 à 20)
        for i in range(1, 25):
            nuance = (row.get(f"Nuance candidat {i}") or "").strip().upper()
            nom_c = (row.get(f"Nom candidat {i}") or "").strip()
            prenom_c = (row.get(f"Prénom candidat {i}") or "").strip()
            pct_exp = parse_pct(row.get(f"% Voix/exprimés {i}"))
            if not nom_c and not nuance:
                continue

            bloc = GRILLE_BLOCS.get(nuance)
            if bloc:
                blocs[f"vote_{bloc}"] = round(blocs[f"vote_{bloc}"] + pct_exp, 2)

            candidats.append({
                "nom": f"{prenom_c} {nom_c}".strip(),
                "etiquette": nuance or "DIV",
                "score_pct": pct_exp,
            })

        candidats.sort(key=lambda x: x["score_pct"], reverse=True)

        resultats_12[code_com] = {
            "code_circo": circo,
            "inscrits": inscrits,
            "votants": votants,
            "2024": {
                "participation_pct": participation,
                **blocs,
                "top3_candidats": candidats[:3],
                # Indicateurs INSEE laissés vides tant que les fichiers INSEE ne sont pas importés
                "taux_chomage_pct": None,
                "taux_retraites_pct": None,
                "revenu_median_eur": None,
                "taux_proprietaires_pct": None,
            },
        }

# Fusion avec les contours communaux
geo = json.loads(FICHIER_CONTOURS.read_text(encoding="utf-8"))
features_ok = []
comptes_circo = {}

for feat in geo.get("features", []):
    p = feat.get("properties", {})
    code = str(p.get("code", "")).strip().zfill(5)
    nom = str(p.get("nom", code)).strip()
    pop = p.get("population")

    res = resultats_12.get(code)
    circo = res["code_circo"] if res else "Inconnue"
    comptes_circo[circo] = comptes_circo.get(circo, 0) + 1

    features_ok.append({
        "type": "Feature",
        "properties": {
            "code_commune": code,
            "nom_commune": nom,
            "population": pop,
            "code_circo": circo,
            "inscrits": res["inscrits"] if res else 0,
            "votants": res["votants"] if res else 0,
            "historique": {"2024": res["2024"]} if res else {},
        },
        "geometry": feat.get("geometry"),
    })

FICHIER_SORTIE.write_text(
    json.dumps({"type": "FeatureCollection", "features": features_ok}, ensure_ascii=False),
    encoding="utf-8",
)
print(f"SUCCÈS : {len(features_ok)} communes de l'Aveyron chargées avec les VRAIS résultats 2024.")
print("Répartition officielle par circonscription :", comptes_circo)
