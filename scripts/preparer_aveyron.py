"""
Script : scripts/preparer_aveyron.py
Rôle   : Récupérer automatiquement le fond de carte actif via l'API data.gouv.fr,
         extraire les 3 circonscriptions de l'Aveyron (1201, 1202, 1203),
         rattacher l'historique 2002-2024 et générer docs/aveyron_data.geojson.
"""

from pathlib import Path
import json
import re
import urllib.request
import pandas as pd
import geopandas as gpd

# ==============================================================================
# 1. CONFIGURATION DES DOSSIERS ET DES CONTOURS OFFICIELS
# ==============================================================================
DOSSIER_RAW = Path("data_raw")
DOSSIER_DOCS = Path("docs")
DOSSIER_RAW.mkdir(exist_ok=True)
DOSSIER_DOCS.mkdir(exist_ok=True)

FICHIER_SORTIE = DOSSIER_DOCS / "aveyron_data.geojson"

# API officielle data.gouv.fr (trouve toujours le lien à jour sans erreur 404)
API_DATASETS_CANDIDATS = [
    "https://www.data.gouv.fr/api/1/datasets/contours-geographiques-des-circonscriptions-legislatives/",
    "https://www.data.gouv.fr/api/1/datasets/contours-detailles-des-circonscriptions-des-legislatives/",
]

NOMS_CIRCOS_AVEYRON = {
    "1201": "1re circonscription (Rodez - Aubrac)",
    "1202": "2e circonscription (Villefranche-de-Rouergue - Decazeville)",
    "1203": "3e circonscription (Millau - Saint-Affrique)",
}


# ==============================================================================
# 2. TÉLÉCHARGEMENT AUTOMATIQUE DU FOND DE CARTE VIA L'API DATA.GOUV.FR
# ==============================================================================
def telecharger_contours_via_api() -> Path:
    """Interroge data.gouv.fr, trouve le GeoJSON actif et le sauvegarde dans data_raw/."""
    destination = DOSSIER_RAW / "circonscriptions_france.geojson"
    headers = {"User-Agent": "Mozilla/5.0 (Predicteur-Legislatives)"}

    for api_url in API_DATASETS_CANDIDATS:
        try:
            req = urllib.request.Request(api_url, headers=headers)
            with urllib.request.urlopen(req, timeout=30) as resp:
                infos = json.loads(resp.read().decode("utf-8"))

            ressources = infos.get("resources", [])
            # Priorité au fichier léger p10 (~5 Mo), sinon tout fichier geojson/json
            url_cible = None
            for r in ressources:
                titre = (r.get("title") or "").lower()
                url_r = r.get("url") or ""
                fmt = (r.get("format") or "").lower()
                if "p10" in titre and ("geojson" in fmt or url_r.endswith(".geojson")):
                    url_cible = url_r
                    break

            if not url_cible:
                for r in ressources:
                    url_r = r.get("url") or ""
                    fmt = (r.get("format") or "").lower()
                    if fmt in ("geojson", "json") or url_r.endswith((".geojson", ".json")):
                        url_cible = url_r
                        break

            if url_cible:
                print(f"      -> Téléchargement depuis : {url_cible}")
                req_dl = urllib.request.Request(url_cible, headers=headers)
                with urllib.request.urlopen(req_dl, timeout=60) as resp_dl:
                    destination.write_bytes(resp_dl.read())
                print(f"      -> Sauvegardé dans {destination} ({destination.stat().st_size / 1024 / 1024:.1f} Mo)")
                return destination

        except Exception as err:
            print(f"      -> Tentative suivante ({err})")

    raise RuntimeError(
        "Impossible de joindre data.gouv.fr. Glissez manuellement un fichier .geojson "
        "ou .zip des circonscriptions dans le dossier data_raw/."
    )


def normaliser_code_circo(valeur) -> str:
    """Convertit '1201', '12-01', '012-01' ou '12_1' en format standard '1201'."""
    texte = str(valeur).strip()
    # Cas '12-01' ou '012-01'
    m = re.match(r"^0?(\d{2})[-_](\d{1,2})$", texte)
    if m:
        return f"{int(m.group(1)):02d}{int(m.group(2)):02d}"
    # Cas '1201' ou '01201'
    chiffres = re.sub(r"\D", "", texte)
    if len(chiffres) == 5 and chiffres.startswith("0"):
        chiffres = chiffres[1:]
    return chiffres


def charger_contours_aveyron() -> gpd.GeoDataFrame:
    """Charge le fond de carte local (ou le télécharge) et isole 1201, 1202, 1203."""
    fichiers_cartes = (
        list(DOSSIER_RAW.glob("*.geojson"))
        + list(DOSSIER_RAW.glob("*.json"))
        + list(DOSSIER_RAW.glob("*.shp"))
        + list(DOSSIER_RAW.glob("*.gpkg"))
        + list(DOSSIER_RAW.glob("*.zip"))
    )

    if fichiers_cartes:
        chemin_carte = fichiers_cartes[0]
        print(f"[1/4] Lecture du fond de carte local : {chemin_carte.name}")
    else:
        print("[1/4] Aucun fond de carte dans data_raw/. Récupération via l'API data.gouv.fr...")
        chemin_carte = telecharger_contours_via_api()

    gdf = gpd.read_file(chemin_carte)

    # Conversion en coordonnées GPS Web (WGS84 / EPSG:4326)
    if gdf.crs is not None and gdf.crs.to_epsg() != 4326:
        gdf = gdf.to_crs(epsg=4326)

    # Recherche automatique de la colonne identifiant les circonscriptions 1201, 1202, 1203
    col_trouvee = False
    for col in gdf.columns:
        if col == "geometry":
            continue
        codes_test = gdf[col].map(normaliser_code_circo)
        if codes_test.isin(["1201", "1202", "1203"]).any():
            gdf["code_circo"] = codes_test
            col_trouvee = True
            break

    # Sinon, combinaison d'une colonne département + colonne numéro de circonscription
    if not col_trouvee:
        cols_min = {c.lower(): c for c in gdf.columns}
        col_dep = next((cols_min[k] for k in ("code_dpt", "cod_dep", "codedepartement", "dep") if k in cols_min), None)
        col_cir = next((cols_min[k] for k in ("num_circ", "cod_cir", "codecirconscription", "circo") if k in cols_min), None)
        if col_dep and col_cir:
            gdf["code_circo"] = (
                gdf[col_dep].astype(str).str.strip().str.zfill(2)
                + gdf[col_cir].astype(str).str.strip().str[-2:].str.zfill(2)
            )
            col_trouvee = True

    if not col_trouvee:
        raise ValueError(f"Colonnes non reconnues dans le fond de carte : {list(gdf.columns)}")

    aveyron = gdf[gdf["code_circo"].isin(["1201", "1202", "1203"])].copy()
    aveyron["nom_circo"] = aveyron["code_circo"].map(NOMS_CIRCOS_AVEYRON)
    aveyron = aveyron[["code_circo", "nom_circo", "geometry"]].sort_values("code_circo")

    print(f"      -> {len(aveyron)} circonscriptions de l'Aveyron extraites avec succès.")
    return aveyron


# ==============================================================================
# 3. PRÉPARATION DE LA STRUCTURE HISTORIQUE (2002 - 2024)
# ==============================================================================
def construire_structure_donnees() -> dict:
    chemin_csv_propre = DOSSIER_RAW / "aveyron_indicateurs.csv"

    if chemin_csv_propre.exists():
        print(f"[2/4] Lecture de vos données réelles depuis {chemin_csv_propre.name}...")
        df = pd.read_csv(chemin_csv_propre, dtype={"code_circo": str})
        donnees_par_circo = {}
        for code, sous_df in df.groupby("code_circo"):
            donnees_par_circo[code] = {}
            for _, ligne in sous_df.iterrows():
                annee = str(int(ligne["annee"]))
                donnees_par_circo[code][annee] = ligne.drop(["code_circo", "annee"]).to_dict()
        return donnees_par_circo

    print("[2/4] Aucun fichier 'aveyron_indicateurs.csv' détecté dans data_raw/.")
    print("      -> Injection du jeu d'amorçage Aveyron (2002-2024) pour tester la carte.")

    annees = ["2002", "2007", "2012", "2017", "2022", "2024"]
    profils_base = {
        "1201": {"rev_med": 22400, "rev_moy": 26100, "chomage": 5.8, "retraites": 31.5, "proprio": 66.0, "droite": 36.0, "centre": 24.0, "gauche": 22.0, "rn": 14.0},
        "1202": {"rev_med": 20600, "rev_moy": 23400, "chomage": 7.1, "retraites": 36.2, "proprio": 72.5, "droite": 22.0, "centre": 19.0, "gauche": 31.0, "rn": 23.0},
        "1203": {"rev_med": 21100, "rev_moy": 24200, "chomage": 6.9, "retraites": 34.8, "proprio": 69.5, "droite": 26.0, "centre": 20.0, "gauche": 28.0, "rn": 22.0},
    }

    donnees = {}
    for code, base in profils_base.items():
        donnees[code] = {}
        for idx, annee in enumerate(annees):
            progression = idx / (len(annees) - 1)
            donnees[code][annee] = {
                "participation_pct": round(71.5 - 14.0 * (1 - abs(progression - 0.65)), 1),
                "vote_extreme_gauche": round(2.5 - 1.0 * progression, 1),
                "vote_gauche": round(base["gauche"] + (3.0 if annee in ["2012", "2024"] else -2.0), 1),
                "vote_centre": round(base["centre"] * (1.25 if annee in ["2017", "2022"] else 0.45), 1),
                "vote_droite": round(base["droite"] * (1.35 if annee in ["2002", "2007"] else 0.75), 1),
                "vote_extreme_droite": round(7.5 + (base["rn"] + 8.0 - 7.5) * (progression ** 1.6), 1),
                "evol_demographique_pct": round(0.45 - 0.15 * idx if code == "1201" else -0.20 + 0.08 * idx, 2),
                "evol_csp_cadres_pts": round(0.6 * idx, 1),
                "taux_chomage_pct": round(base["chomage"] + (1.4 if annee == "2012" else 0.0), 1),
                "taux_creation_entreprises_pct": round(7.5 + 5.2 * progression, 1),
                "taux_retraites_pct": round(base["retraites"] - 6.0 + 6.0 * progression, 1),
                "revenu_median_eur": int(base["rev_med"] * (0.72 + 0.28 * progression)),
                "revenu_moyen_eur": int(base["rev_moy"] * (0.71 + 0.29 * progression)),
                "taux_scolarisation_18_24_pct": round(48.0 + 6.5 * progression if code == "1201" else 36.0 + 4.0 * progression, 1),
                "taux_proprietaires_pct": round(base["proprio"] - 1.5 + 1.5 * progression, 1),
                "temps_acces_services_min": round(6.8 if code == "1201" else 9.4, 1),
                "acces_sante_apl_mg": round(3.8 - 0.6 * progression if code == "1201" else 3.2 - 0.7 * progression, 2),
            }
    return donnees


# ==============================================================================
# 4. EXPORT EN GEOJSON PRÊT POUR LA CARTE WEB
# ==============================================================================
def exporter_geojson_final():
    aveyron_gdf = charger_contours_aveyron()
    historique = construire_structure_donnees()

    print("[3/4] Assemblage de la géométrie et de l'historique 2002-2024...")
    geojson_dict = json.loads(aveyron_gdf.to_json())

    for feature in geojson_dict["features"]:
        code = feature["properties"]["code_circo"]
        feature["properties"]["historique"] = historique.get(code, {})

    print(f"[4/4] Écriture du fichier final : {FICHIER_SORTIE}")
    with open(FICHIER_SORTIE, "w", encoding="utf-8") as f:
        json.dump(geojson_dict, f, ensure_ascii=False, indent=2)

    taille_ko = FICHIER_SORTIE.stat().st_size / 1024
    print(f"Terminé avec succès ! Fichier généré ({taille_ko:.1f} Ko) prêt pour docs/index.html.")


if __name__ == "__main__":
    exporter_geojson_final()
    