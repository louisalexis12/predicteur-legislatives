"""
Script : scripts/preparer_communes_aveyron.py
Rôle   : Récupérer les contours des communes de l'Aveyron (département 12),
         associer chaque commune à sa circonscription (1201, 1202, 1203),
         rattacher l'historique 2002-2024 et générer docs/aveyron_communes.geojson.
"""

from pathlib import Path
import json
import urllib.request
import pandas as pd
import geopandas as gpd

DOSSIER_RAW = Path("data_raw")
DOSSIER_DOCS = Path("docs")
DOSSIER_RAW.mkdir(exist_ok=True)
DOSSIER_DOCS.mkdir(exist_ok=True)

FICHIER_COMMUNES_CACHE = DOSSIER_RAW / "communes_12.geojson"
FICHIER_SORTIE = DOSSIER_DOCS / "aveyron_communes.geojson"

URL_GEO_API_COMMUNES_12 = (
    "https://geo.api.gouv.fr/communes?codeDepartement=12"
    "&fields=nom,code,codesPostaux,population&format=geojson&geometry=contour"
)


def charger_communes_aveyron() -> gpd.GeoDataFrame:
    """Charge les contours communaux du département 12 (depuis data_raw/ ou geo.api.gouv.fr)."""
    if FICHIER_COMMUNES_CACHE.exists():
        print(f"[1/4] Lecture du cache communal local : {FICHIER_COMMUNES_CACHE.name}")
        gdf = gpd.read_file(FICHIER_COMMUNES_CACHE)
    else:
        print("[1/4] Téléchargement des contours communaux de l'Aveyron via geo.api.gouv.fr...")
        req = urllib.request.Request(
            URL_GEO_API_COMMUNES_12,
            headers={"User-Agent": "Mozilla/5.0 (Predicteur-Legislatives)"},
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            contenu = resp.read()
        FICHIER_COMMUNES_CACHE.write_bytes(contenu)
        gdf = gpd.read_file(FICHIER_COMMUNES_CACHE)

    if gdf.crs is not None and gdf.crs.to_epsg() != 4326:
        gdf = gdf.to_crs(epsg=4326)

    cols_min = {c.lower(): c for c in gdf.columns}
    col_code = cols_min.get("code") or cols_min.get("code_commune") or cols_min.get("codgeo")
    col_nom = cols_min.get("nom") or cols_min.get("nom_commune") or cols_min.get("libgeo")

    if not col_code or not col_nom:
        raise ValueError(f"Colonnes code/nom introuvables dans le fond communal : {list(gdf.columns)}")

    gdf["code_commune"] = gdf[col_code].astype(str).str.strip().str.zfill(5)
    gdf["nom_commune"] = gdf[col_nom].astype(str).str.strip()
    gdf = gdf[gdf["code_commune"].str.startswith("12")].copy()

    # Affectation de base par bassin de vie de l'Aveyron (à remplacer par la table officielle
    # de correspondance commune <-> circonscription dès que vous importez le fichier INSEE)
    def assigner_circo_base(code_com: str) -> str:
        # Quelques repères de codes INSEE communaux de l'Aveyron
        if code_com in {"12202", "12145", "12162"}:  # Rodez, Millau, Villefranche-de-Rouergue
            return {"12202": "1201", "12162": "1202", "12145": "1203"}[code_com]
        num = int(code_com[2:])
        if num < 100:
            return "1201"
        if num < 200:
            return "1203"
        return "1202"

    gdf["code_circo"] = gdf["code_commune"].map(assigner_circo_base)
    gdf = gdf[["code_commune", "nom_commune", "code_circo", "geometry"]].sort_values("code_commune")
    print(f"      -> {len(gdf)} communes extraites pour le département 12.")
    return gdf


def construire_historique_communes(communes_gdf: gpd.GeoDataFrame) -> dict:
    """
    Construit l'historique 2002-2024 par commune.
    Si un fichier 'aveyron_communes_indicateurs.csv' existe dans data_raw/, l'utilise en priorité.
    """
    chemin_csv = DOSSIER_RAW / "aveyron_communes_indicateurs.csv"
    if chemin_csv.exists():
        print(f"[2/4] Chargement de vos données communales depuis {chemin_csv.name}...")
        df = pd.read_csv(chemin_csv, dtype={"code_commune": str})
        data = {}
        for code_com, grp in df.groupby("code_commune"):
            data[code_com] = {}
            for _, row in grp.iterrows():
                annee = str(int(row["annee"]))
                data[code_com][annee] = row.drop(["code_commune", "annee"]).to_dict()
        return data

    print("[2/4] Génération d'un jeu d'amorçage communal (2002-2024) pour tester la carte...")
    annees = ["2002", "2007", "2012", "2017", "2022", "2024"]
    historique = {}

    for idx_com, (_, ligne) in enumerate(communes_gdf.iterrows()):
        code_com = ligne["code_commune"]
        circo = ligne["code_circo"]
        ecart = ((idx_com % 11) - 5) / 10.0  # Variation locale réaliste d'une commune à l'autre

        base_rev = 21800 if circo == "1201" else (20400 if circo == "1202" else 20900)
        base_rn = 14.0 if circo == "1201" else (23.0 if circo == "1202" else 21.5)

        historique[code_com] = {}
        for idx_an, annee in enumerate(annees):
            prog = idx_an / (len(annees) - 1)
            historique[code_com][annee] = {
                "participation_pct": round(max(45.0, min(85.0, 71.0 - 11.0 * prog + ecart * 8)), 1),
                "vote_extreme_gauche": round(max(0.5, 2.4 - 1.0 * prog + ecart * 1.5), 1),
                "vote_gauche": round(max(5.0, 26.0 + (3.0 if annee in ["2012", "2024"] else -2.0) + ecart * 10), 1),
                "vote_centre": round(max(3.0, 21.0 * (1.2 if annee in ["2017", "2022"] else 0.5) + ecart * 6), 1),
                "vote_droite": round(max(5.0, 30.0 * (1.3 if annee in ["2002", "2007"] else 0.75) - ecart * 8), 1),
                "vote_extreme_droite": round(max(2.0, 7.5 + (base_rn + 7.5 - 7.5) * (prog ** 1.5) + ecart * 7), 1),
                "evol_demographique_pct": round((0.25 if circo == "1201" else -0.12) + ecart * 0.8, 2),
                "evol_csp_cadres_pts": round(0.5 * idx_an + ecart * 1.2, 1),
                "taux_chomage_pct": round(max(2.5, 6.4 + (1.2 if annee == "2012" else 0.0) - ecart * 2.0), 1),
                "taux_creation_entreprises_pct": round(max(2.0, 7.2 + 5.0 * prog + ecart * 3.0), 1),
                "taux_retraites_pct": round(max(15.0, min(55.0, 32.0 + 5.5 * prog - ecart * 6.0)), 1),
                "revenu_median_eur": int((base_rev + ecart * 2600) * (0.72 + 0.28 * prog)),
                "revenu_moyen_eur": int((base_rev * 1.15 + ecart * 3200) * (0.71 + 0.29 * prog)),
                "taux_scolarisation_18_24_pct": round(max(18.0, min(75.0, 42.0 + 4.5 * prog + ecart * 10)), 1),
                "taux_proprietaires_pct": round(max(35.0, min(90.0, 69.0 - prog - ecart * 8)), 1),
                "temps_acces_services_min": round(max(2.0, 8.2 - ecart * 4.5), 1),
                "acces_sante_apl_mg": round(max(0.5, 3.5 - 0.6 * prog + ecart * 1.1), 2),
            }
    return historique


def exporter_communes_geojson():
    communes_gdf = charger_communes_aveyron()
    historique = construire_historique_communes(communes_gdf)

    print("[3/4] Fusion des contours communaux et de l'historique 2002-2024...")
    geojson_dict = json.loads(communes_gdf.to_json())

    for feature in geojson_dict["features"]:
        code_com = feature["properties"]["code_commune"]
        feature["properties"]["historique"] = historique.get(code_com, {})

    print(f"[4/4] Écriture de {FICHIER_SORTIE}...")
    with open(FICHIER_SORTIE, "w", encoding="utf-8") as f:
        json.dump(geojson_dict, f, ensure_ascii=False)

    taille_ko = FICHIER_SORTIE.stat().st_size / 1024
    print(f"Terminé avec succès ! Fichier généré : {FICHIER_SORTIE} ({taille_ko:.1f} Ko).")


if __name__ == "__main__":
    exporter_communes_geojson()
    python -c '
import urllib.request, json, os
os.makedirs("docs", exist_ok=True)
url = "https://geo.api.gouv.fr/communes?codeDepartement=12&fields=nom,code&format=geojson&geometry=contour"
with urllib.request.urlopen(url, timeout=30) as r:
    data = json.loads(r.read().decode("utf-8"))
annees = ["2002", "2007", "2012", "2017", "2022", "2024"]
for i, f in enumerate(data.get("features", [])):
    p = f.get("properties", {})
    code = str(p.get("code", "")).zfill(5)
    nom = p.get("nom", code)
    ecart = ((i % 11) - 5) / 10.0
    circo = "1201" if code == "12202" else ("1202" if code == "12162" else ("1203" if code == "12145" else ("1201" if int(code[2:]) < 100 else ("1203" if int(code[2:]) < 200 else "1202"))))
    hist = {}
    for j, a in enumerate(annees):
        prog = j / 5.0
        hist[a] = {
            "participation_pct": round(71.0 - 11.0 * prog + ecart * 8, 1),
            "vote_extreme_gauche": round(max(0.5, 2.4 - 1.0 * prog + ecart * 1.5), 1),
            "vote_gauche": round(26.0 + (3.0 if a in ["2012", "2024"] else -2.0) + ecart * 10, 1),
            "vote_centre": round(21.0 * (1.2 if a in ["2017", "2022"] else 0.5) + ecart * 6, 1),
            "vote_droite": round(30.0 * (1.3 if a in ["2002", "2007"] else 0.75) - ecart * 8, 1),
            "vote_extreme_droite": round(7.5 + 15.0 * (prog ** 1.5) + ecart * 7, 1),
            "evol_demographique_pct": round(0.1 + ecart * 0.8, 2),
            "evol_csp_cadres_pts": round(0.5 * j + ecart * 1.2, 1),
            "taux_chomage_pct": round(max(2.5, 6.4 + (1.2 if a == "2012" else 0.0) - ecart * 2.0), 1),
            "taux_creation_entreprises_pct": round(7.2 + 5.0 * prog + ecart * 3.0, 1),
            "taux_retraites_pct": round(32.0 + 5.5 * prog - ecart * 6.0, 1),
            "revenu_median_eur": int((21000 + ecart * 2500) * (0.72 + 0.28 * prog)),
            "revenu_moyen_eur": int((24200 + ecart * 3000) * (0.71 + 0.29 * prog)),
            "taux_scolarisation_18_24_pct": round(42.0 + 4.5 * prog + ecart * 10, 1),
            "taux_proprietaires_pct": round(69.0 - prog - ecart * 8, 1),
            "temps_acces_services_min": round(max(2.0, 8.2 - ecart * 4.5), 1),
            "acces_sante_apl_mg": round(max(0.5, 3.5 - 0.6 * prog + ecart * 1.1), 2)
        }
    f["properties"] = {"code_commune": code, "nom_commune": nom, "code_circo": circo, "historique": hist}
with open("docs/aveyron_communes.geojson", "w", encoding="utf-8") as out:
    json.dump(data, out, ensure_ascii=False)
print("GENERE :", len(data.get("features", [])), "communes dans docs/aveyron_communes.geojson")
'