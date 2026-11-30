import json
import urllib.request
from pathlib import Path
import geopandas as gpd

DOSSIER_RAW = Path("data_raw")
DOSSIER_DOCS = Path("docs")
DOSSIER_RAW.mkdir(exist_ok=True)

FICHIER_COMMUNES = DOSSIER_DOCS / "aveyron_communes.geojson"
FICHIER_CIRCOS_CACHE = DOSSIER_RAW / "circonscriptions_france.geojson"

if not FICHIER_COMMUNES.exists():
    raise FileNotFoundError("docs/aveyron_communes.geojson est introuvable.")

# Récupération du fond des circonscriptions via l'API data.gouv.fr si absent
if not FICHIER_CIRCOS_CACHE.exists():
    api_url = "https://www.data.gouv.fr/api/1/datasets/contours-geographiques-des-circonscriptions-legislatives/"
    req = urllib.request.Request(api_url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        meta = json.loads(r.read().decode("utf-8"))
    url_geojson = None
    for res in meta.get("resources", []):
        u = res.get("url") or ""
        fmt = (res.get("format") or "").lower()
        if "p10" in (res.get("title") or "").lower() and ("geojson" in fmt or u.endswith(".geojson")):
            url_geojson = u
            break
    if not url_geojson:
        for res in meta.get("resources", []):
            u = res.get("url") or ""
            fmt = (res.get("format") or "").lower()
            if fmt in ("geojson", "json") or u.endswith((".geojson", ".json")):
                url_geojson = u
                break
    if not url_geojson:
        raise RuntimeError("Aucun GeoJSON de circonscriptions trouvé sur data.gouv.fr.")
    req_dl = urllib.request.Request(url_geojson, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req_dl, timeout=60) as r_dl:
        FICHIER_CIRCOS_CACHE.write_bytes(r_dl.read())

circos_gdf = gpd.read_file(FICHIER_CIRCOS_CACHE)
if circos_gdf.crs and circos_gdf.crs.to_epsg() != 4326:
    circos_gdf = circos_gdf.to_crs(epsg=4326)

# Identification de la colonne code circonscription (ex: 1201, 1202, 1203)
col_code = None
for c in circos_gdf.columns:
    if c == "geometry":
        continue
    vals = circos_gdf[c].astype(str).str.replace("-", "").str.strip()
    if vals.isin(["1201", "1202", "1203"]).any():
        circos_gdf["code_circo_off"] = vals
        col_code = "code_circo_off"
        break

if not col_code:
    raise ValueError(f"Colonne circonscription non trouvée dans {list(circos_gdf.columns)}")

circos_12 = circos_gdf[circos_gdf["code_circo_off"].isin(["1201", "1202", "1203"])][["code_circo_off", "geometry"]].copy()

# Projection métrique (Lambert-93 EPSG:2154) pour des calculs d'intersection précis
communes_gdf = gpd.read_file(FICHIER_COMMUNES)
if communes_gdf.crs and communes_gdf.crs.to_epsg() != 4326:
    communes_gdf = communes_gdf.to_crs(epsg=4326)

communes_m = communes_gdf.to_crs(epsg=2154)
circos_m = circos_12.to_crs(epsg=2154)

# Jointure spatiale avec calcul de la surface d'intersection maximale par commune
inter = gpd.overlay(communes_m[["code_commune", "geometry"]], circos_m, how="intersection")
inter["aire_inter"] = inter.geometry.area
meilleure_circo = (
    inter.sort_values("aire_inter", ascending=False)
    .drop_duplicates("code_commune")
    .set_index("code_commune")["code_circo_off"]
    .to_dict()
)

# Réinjection de code_circo dans docs/aveyron_communes.geojson en conservant 'historique'
raw_data = json.loads(FICHIER_COMMUNES.read_text(encoding="utf-8"))
for feat in raw_data.get("features", []):
    props = feat.get("properties", {})
    code_com = props.get("code_commune")
    if code_com in meilleure_circo:
        props["code_circo"] = meilleure_circo[code_com]

FICHIER_COMMUNES.write_text(json.dumps(raw_data, ensure_ascii=False), encoding="utf-8")
print("Mise à jour terminée pour", len(meilleure_circo), "communes.")
