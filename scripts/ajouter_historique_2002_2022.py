import csv
import json
import urllib.request
from pathlib import Path

DOSSIER_RAW = Path("data_raw")
DOSSIER_RAW.mkdir(exist_ok=True)
FICHIER_GEOJSON = Path("docs/aveyron_communes.geojson")

if not FICHIER_GEOJSON.exists():
    raise FileNotFoundError("docs/aveyron_communes.geojson introuvable.")

GRILLE_BLOCS = {
    # Extrême gauche (rouge vif)
    "EXG": "extreme_gauche", "LO": "extreme_gauche", "LCR": "extreme_gauche", "NPA": "extreme_gauche",
    "LFI": "extreme_gauche", "FI": "extreme_gauche", "NUP": "extreme_gauche", "UG": "extreme_gauche",
    "NFP": "extreme_gauche", "PCF": "extreme_gauche", "COM": "extreme_gauche", "FG": "extreme_gauche",
    # Gauche (rose)
    "SOC": "gauche", "PS": "gauche", "DVG": "gauche", "ECO": "gauche",
    "VEC": "gauche", "EELV": "gauche", "RDG": "gauche", "PRG": "gauche",
    # Centre (orange)
    "ENS": "centre", "REM": "centre", "LREM": "centre", "MDM": "centre",
    "MODM": "centre", "HOR": "centre", "DVC": "centre", "UDI": "centre",
    "UDF": "centre", "CEN": "centre",
    # Droite (bleu)
    "LR": "droite", "UMP": "droite", "DVD": "droite", "DSV": "droite", "NC": "droite", "MPF": "droite",
    # Extrême droite (bleu très foncé)
    "RN": "extreme_droite", "FN": "extreme_droite", "UXD": "extreme_droite",
    "REC": "extreme_droite", "EXD": "extreme_droite", "MNR": "extreme_droite",
}

def to_float(val):
    if not val:
        return 0.0
    txt = str(val).replace("%", "").replace(",", ".").strip()
    try:
        return round(float(txt), 2)
    except ValueError:
        return 0.0

def telecharger_ressource_subcom(slug, annee):
    cache = DOSSIER_RAW / f"leg_{annee}_t1_communes.txt"
    if cache.exists() and cache.stat().st_size > 10000:
        return cache
    api = f"https://www.data.gouv.fr/api/1/datasets/{slug}/"
    req = urllib.request.Request(api, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        meta = json.loads(r.read().decode("utf-8"))
    url_dl = None
    for res in meta.get("resources", []):
        titre = (res.get("title") or "").lower()
        u = res.get("url") or ""
        if ("subcom" in titre or "commune" in titre) and (u.endswith(".txt") or u.endswith(".csv")):
            url_dl = u
            break
    if not url_dl:
        return None
    print(f"  -> Téléchargement {annee} : {url_dl}")
    req_dl = urllib.request.Request(url_dl, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req_dl, timeout=90) as r_dl:
        cache.write_bytes(r_dl.read())
    return cache

def parser_fichier_mi(chemin):
    """Parse un fichier TXT/CSV du Ministère de l'Intérieur (format standard subcom T1)."""
    res = {}
    with open(chemin, "r", encoding="latin-1", errors="replace") as f:
        sample = f.read(2048)
        f.seek(0)
        delim = ";" if sample.count(";") >= sample.count(",") else ","
        reader = csv.reader(f, delimiter=delim)
        header = next(reader, [])
        # Repère l'index où commencent les blocs candidats (colonne 'N°Panneau' ou 'Nuance')
        idx_dep = 0
        idx_com = 2
        idx_vot_pct = next((i for i, h in enumerate(header) if "% vot/ins" in h.lower() or "% votants" in h.lower()), 8)
        idx_cand_start = next((i for i, h in enumerate(header) if "panneau" in h.lower()), 21)

        for row in reader:
            if len(row) <= idx_cand_start:
                continue
            dep = row[idx_dep].strip().zfill(2)
            if dep != "12":
                continue
            com_brut = row[idx_com].strip()
            code_com = com_brut.zfill(5) if len(com_brut) >= 4 else ("12" + com_brut.zfill(3))
            part = to_float(row[idx_vot_pct]) if idx_vot_pct < len(row) else 0.0

            blocs = {
                "vote_extreme_gauche": 0.0,
                "vote_gauche": 0.0,
                "vote_centre": 0.0,
                "vote_droite": 0.0,
                "vote_extreme_droite": 0.0,
            }
            candidats = []
            # Chaque candidat occupe 8 colonnes : N°Panneau, Sexe, Nom, Prénom, Nuance, Voix, % Voix/Ins, % Voix/Exp
            i = idx_cand_start
            while i + 7 < len(row):
                nom_c = row[i + 2].strip()
                prenom_c = row[i + 3].strip()
                nuance = row[i + 4].strip().upper()
                pct_exp = to_float(row[i + 7])
                if nom_c or nuance:
                    b = GRILLE_BLOCS.get(nuance)
                    if b:
                        blocs[f"vote_{b}"] = round(blocs[f"vote_{b}"] + pct_exp, 2)
                    candidats.append({
                        "nom": f"{prenom_c} {nom_c}".strip(),
                        "etiquette": nuance or "DIV",
                        "score_pct": pct_exp,
                    })
                i += 8
            candidats.sort(key=lambda x: x["score_pct"], reverse=True)
            res[code_com] = {
                "participation_pct": part,
                **blocs,
                "top3_candidats": candidats[:3],
            }
    return res

DATASETS = {
    "2022": "elections-legislatives-des-12-et-19-juin-2022-resultats-definitifs-du-premier-tour",
    "2017": "elections-legislatives-des-11-et-18-juin-2017-resultats-par-communes-du-1er-tour",
    "2012": "elections-legislatives-2012-resultats-572077",
    "2007": "elections-legislatives-2007-resultats-572074",
    "2002": "elections-legislatives-2002-resultats-572071",
}

geo = json.loads(FICHIER_GEOJSON.read_text(encoding="utf-8"))
annees_chargees = ["2024"]

for annee, slug in DATASETS.items():
    try:
        f_dl = telecharger_ressource_subcom(slug, annee)
        if not f_dl:
            print(f"[{annee}] Ressource TXT/CSV non trouvée automatiquement.")
            continue
        parsed = parser_fichier_mi(f_dl)
        nb = 0
        for feat in geo.get("features", []):
            p = feat.get("properties", {})
            code = str(p.get("code_commune", "")).strip().zfill(5)
            if code in parsed:
                p.setdefault("historique", {})[annee] = parsed[code]
                nb += 1
        if nb > 0:
            annees_chargees.append(annee)
        print(f"[{annee}] {nb} communes de l'Aveyron ajoutées.")
    except Exception as e:
        print(f"[{annee}] Ignoré ({e})")

annees_chargees = sorted(set(annees_chargees))
FICHIER_GEOJSON.write_text(json.dumps(geo, ensure_ascii=False), encoding="utf-8")
print("Terminé ! Années disponibles dans docs/aveyron_communes.geojson :", annees_chargees)
