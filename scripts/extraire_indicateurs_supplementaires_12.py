import csv, itertools, json, urllib.request
from pathlib import Path
import duckdb

RAW = Path("data_raw")
RAW.mkdir(exist_ok=True)
GEO_FILE = Path("docs/aveyron_communes.geojson")
OUT_FILE = Path("docs/indicateurs_supplementaires_12.json")

geo = json.loads(GEO_FILE.read_text(encoding="utf-8"))
pops = {}
for f in geo.get("features", []):
    p = f.get("properties", {})
    c = str(p.get("code_commune", "")).strip().zfill(5)
    pops[c] = p.get("population") or p.get("historique", {}).get("2024", {}).get("population")

out = {c: {} for c in pops}
con = duckdb.connect()
con.execute("INSTALL httpfs; LOAD httpfs;")

def dl(url, dest, timeout=120):
    if dest.exists() and dest.stat().st_size > 1000:
        return dest
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        dest.write_bytes(r.read())
    return dest

def walk_labels(obj, res):
    if isinstance(obj, dict):
        if "code" in obj and "label" in obj:
            lbl = obj["label"]
            res[str(obj["code"])] = (lbl.get("fr", "") if isinstance(lbl, dict) else str(lbl)).lower()
        for v in obj.values():
            walk_labels(v, res)
    elif isinstance(obj, list):
        for x in obj:
            walk_labels(x, res)

def melodi_slice(ds_id, fname, hints):
    pq = dl(f"https://api.insee.fr/melodi/file/{ds_id}/PARQUET", RAW / fname)
    labels = {}
    try:
        req = urllib.request.Request(f"https://api.insee.fr/melodi/range/{ds_id}", headers={"User-Agent": "Mozilla/5.0"})
        walk_labels(json.loads(urllib.request.urlopen(req, timeout=30).read().decode("utf-8")), labels)
    except Exception:
        pass
    cols = [r[0] for r in con.execute(f"DESCRIBE SELECT * FROM read_parquet('{pq}')").fetchall()]
    tcol = next((c for h in hints for c in cols if h == c.upper() or h in c.upper()), None)
    if not tcol:
        return {}, labels, []
    max_an = con.execute(f"SELECT MAX(CAST(TIME_PERIOD AS VARCHAR)) FROM read_parquet('{pq}')").fetchone()[0]
    meta_cols = {"GEO", "GEO_OBJECT", "TIME_PERIOD", "OBS_VALUE", "OBS_STATUS", tcol}
    conds = ["CAST(GEO_OBJECT AS VARCHAR) = 'COM'", f"CAST(TIME_PERIOD AS VARCHAR) = '{max_an}'", "TRY_CAST(OBS_VALUE AS DOUBLE) IS NOT NULL"]
    for c in cols:
        if c in meta_cols or "STATUS" in c.upper():
            continue
        stats = con.execute(f"SELECT CAST({c} AS VARCHAR), COUNT(DISTINCT CAST({tcol} AS VARCHAR)), MAX(TRY_CAST(OBS_VALUE AS DOUBLE)) FROM read_parquet('{pq}') WHERE {' AND '.join(conds)} AND CAST(GEO AS VARCHAR) = '12202' GROUP BY 1").fetchall()
        valid = [r for r in stats if r[1] > 1] or stats
        if not valid:
            continue
        vmap = {r[0]: r[2] or 0.0 for r in valid}
        chosen = next((pref for pref in ("_T", "DW_MAIN", "DWELLINGS", "POP", "1") if pref in vmap), max(vmap.items(), key=lambda x: x[1])[0])
        conds.append(f"CAST({c} AS VARCHAR) = '{chosen}'")
    rows = con.execute(f"SELECT LPAD(CAST(GEO AS VARCHAR), 5, '0'), CAST({tcol} AS VARCHAR), SUM(TRY_CAST(OBS_VALUE AS DOUBLE)) FROM read_parquet('{pq}') WHERE {' AND '.join(conds)} AND CAST(GEO AS VARCHAR) LIKE '12%' GROUP BY 1, 2").fetchall()
    data = {}
    for g, k, v in rows:
        if g in out and v is not None:
            data.setdefault(g, {})[k] = v
    rodez = {k: v for k, v in data.get("12202", {}).items() if k != "_T" and v > 0}
    drop = set()
    for k, val in rodez.items():
        if val < 5:
            continue
        smaller = [x for x in rodez.items() if x[0] != k and x[1] < val * 0.99]
        for rlen in (2, 3, 4):
            if any(abs(sum(x[1] for x in comb) - val) <= val * 0.01 for comb in itertools.combinations(smaller, rlen)):
                drop.add(k)
                break
    return data, labels, [k for k in rodez if k not in drop]

pq_comp = RAW / "insee_comparateur.parquet"
if pq_comp.exists():
    print("[1/8] Logements vacants, résidences secondaires, densité...")
    rows = con.execute(f"SELECT LPAD(CAST(GEO AS VARCHAR), 5, '0'), CAST(TAB_MEASURE AS VARCHAR), CAST(TIME_PERIOD AS VARCHAR), TRY_CAST(OBS_VALUE AS DOUBLE) FROM read_parquet('{pq_comp}') WHERE CAST(GEO_OBJECT AS VARCHAR) = 'COM' AND CAST(GEO AS VARCHAR) LIKE '12%' AND TAB_MEASURE IN ('DWELLINGS','DWELLINGS_OCS_DW_VAC','DWELLINGS_OCS_DW_SEC_DW_OCC','POP','SUP') AND TRY_CAST(OBS_VALUE AS DOUBLE) IS NOT NULL").fetchall()
    tmp = {}
    for c, m, per, v in rows:
        tmp.setdefault(c, {}).setdefault(m, {})[per] = v
    for c, mdict in tmp.items():
        if c not in out:
            continue
        last = lambda k: mdict[k][max(mdict[k])] if k in mdict and mdict[k] else None
        dw, vac, sec, pop_v, sup_v = last("DWELLINGS"), last("DWELLINGS_OCS_DW_VAC"), last("DWELLINGS_OCS_DW_SEC_DW_OCC"), last("POP"), last("SUP")
        if dw and dw > 0:
            if vac is not None: out[c]["taux_logements_vacants_pct"] = round(vac / dw * 100, 1)
            if sec is not None: out[c]["taux_residences_secondaires_pct"] = round(sec / dw * 100, 1)
        if pop_v and sup_v and sup_v > 0:
            out[c]["densite_hab_km2"] = round(pop_v / sup_v, 1)

try:
    print("[2/8] CSP (Agriculteurs, Cadres, Ouvriers/Employés)...")
    d_csp, _, _ = melodi_slice("DS_RP_POPULATION_PRINC", "melodi_pop.parquet", ["PCS", "CS"])
    for c, d in d_csp.items():
        act = sum(d.get(k, 0) for k in ("1", "2", "3", "4", "5", "6"))
        if act > 0:
            out[c]["taux_agriculteurs_pct"] = round(d.get("1", 0) / act * 100, 1)
            out[c]["taux_cadres_pct"] = round(d.get("3", 0) / act * 100, 1)
            out[c]["taux_ouvriers_employes_pct"] = round((d.get("5", 0) + d.get("6", 0)) / act * 100, 1)
except Exception as e:
    print("  ! CSP :", e)

try:
    print("[3/8] Précarité de l'emploi...")
    d_emp, l_emp, dj_emp = melodi_slice("DS_RP_EMPLOI_LR_PRINC", "melodi_emploi.parquet", ["EMPFORM"])
    prec_keys = [k for k in dj_emp if any(w in l_emp.get(k, "") for w in ("cdd", "déterminée", "intérim", "temporaire", "apprenti", "stag", "aidé"))]
    for c, d in d_emp.items():
        tot = d.get("_T") or sum(d.get(k, 0) for k in dj_emp)
        if tot > 0 and prec_keys:
            out[c]["taux_emploi_precaire_pct"] = round(sum(d.get(k, 0) for k in prec_keys) / tot * 100, 1)
except Exception as e:
    print("  ! Précarité :", e)

try:
    print("[4/8] Diplômes, voiture, habitat, ménages et équipements BPE...")
    d_dip, l_dip, dj_dip = melodi_slice("DS_RP_DIPLOMES_PRINC", "melodi_diplomes.parquet", ["EDUC", "DIPL"])
    sup_k = [k for k in dj_dip if any(w in l_dip.get(k, "") for w in ("supérieur", "bac +", "bac+", "doctorat", "master", "licence", "bts", "dut"))] or [k for k in dj_dip if k[:1] in ("5", "6", "7", "8")]
    sans_k = [k for k in dj_dip if any(w in l_dip.get(k, "") for w in ("aucun", "sans dipl", "certificat d'études", "cep", "brevet", "dnb"))] or [k for k in dj_dip if k.startswith(("001", "100", "200"))]
    for c, d in d_dip.items():
        tot = d.get("_T") or sum(d.get(k, 0) for k in dj_dip)
        if tot > 0:
            if sup_k: out[c]["taux_diplomes_sup_pct"] = min(100.0, round(sum(d.get(k, 0) for k in sup_k) / tot * 100, 1))
            if sans_k: out[c]["taux_sans_diplome_pct"] = min(100.0, round(sum(d.get(k, 0) for k in sans_k) / tot * 100, 1))

    d_nav, l_nav, dj_nav = melodi_slice("DS_RP_NAVETTES_PRINC", "melodi_navettes.parquet", ["TRANS"])
    voit_k = ["5"] if "5" in d_nav.get("12202", {}) else [k for k in dj_nav if "voiture" in l_nav.get(k, "")]
    for c, d in d_nav.items():
        tot = d.get("_T") or sum(d.get(k, 0) for k in dj_nav)
        if tot > 0 and voit_k: out[c]["taux_voiture_travail_pct"] = min(100.0, round(sum(d.get(k, 0) for k in voit_k) / tot * 100, 1))

    d_log, l_log, dj_log = melodi_slice("DS_RP_LOGEMENT_PRINC", "melodi_logement.parquet", ["TDW"])
    mais_k = ["1"] if "1" in d_log.get("12202", {}) else [k for k in dj_log if "maison" in l_log.get(k, "")]
    for c, d in d_log.items():
        tot = d.get("_T") or sum(d.get(k, 0) for k in dj_log)
        if tot > 0 and mais_k: out[c]["taux_maisons_pct"] = min(100.0, round(sum(d.get(k, 0) for k in mais_k) / tot * 100, 1))

    d_men, l_men, dj_men = melodi_slice("DS_RP_MENAGES_PRINC", "melodi_menages.parquet", ["TPH", "MEN"])
    seul_k = [k for k in dj_men if any(w in l_men.get(k, "") for w in ("seule", "une personne"))] or [k for k in dj_men if k in ("11", "12", "1", "10")]
    mono_k = [k for k in dj_men if "monoparent" in l_men.get(k, "")] or [k for k in dj_men if k in ("21", "22", "31", "32", "2")]
    for c, d in d_men.items():
        tot = d.get("_T") or sum(d.get(k, 0) for k in dj_men)
        if tot > 0:
            if seul_k: out[c]["taux_menages_seuls_pct"] = min(100.0, round(sum(d.get(k, 0) for k in seul_k) / tot * 100, 1))
            if mono_k: out[c]["taux_familles_monoparentales_pct"] = min(100.0, round(sum(d.get(k, 0) for k in mono_k) / tot * 100, 1))

    d_bpe, _, dj_bpe = melodi_slice("DS_BPE", "melodi_bpe.parquet", ["FACILITY_TYPE", "TYPEQU", "FACILITY_DOM"])
    for c, d in d_bpe.items():
        nb_eq = d.get("_T") if "_T" in d else sum(d.get(k, 0) for k in dj_bpe)
        if nb_eq is not None and pops.get(c): out[c]["equipements_1000_hab"] = round(nb_eq / pops[c] * 1000.0, 1)
except Exception as e:
    print("  ! Melodi :", e)

try:
    print("[5/8] Immobilier DVF (€/m²)...")
    dvf_files = []
    for an in ("2025", "2024", "2023"):
        try: dvf_files.append(str(dl(f"https://files.data.gouv.fr/geo-dvf/latest/csv/{an}/departements/12.csv.gz", RAW / f"dvf_12_{an}.csv.gz", 45)))
        except Exception: pass
    if dvf_files:
        flist = ", ".join(f"'{p}'" for p in dvf_files)
        for c, med in con.execute(f"WITH ventes AS (SELECT id_mutation, LPAD(CAST(code_commune AS VARCHAR), 5, '0') AS c, MAX(TRY_CAST(valeur_fonciere AS DOUBLE)) AS prix, SUM(CASE WHEN type_local IN ('Maison','Appartement') THEN COALESCE(TRY_CAST(surface_reelle_bati AS DOUBLE), 0) ELSE 0 END) AS surf FROM read_csv_auto([{flist}], ignore_errors=true) WHERE nature_mutation = 'Vente' GROUP BY 1, 2) SELECT c, MEDIAN(prix / surf) FROM ventes WHERE surf BETWEEN 15 AND 400 AND prix BETWEEN 10000 AND 1500000 AND (prix / surf) BETWEEN 300 AND 6000 GROUP BY 1").fetchall():
            if c in out and med: out[c]["prix_immo_m2_eur"] = int(round(med))
except Exception as e:
    print("  ! DVF :", e)

try:
    print("[6/8] Fiscalité locale (TFB)...")
    f_fisc = dl("https://data.economie.gouv.fr/api/explore/v2.1/catalog/datasets/fiscalite-locale-des-particuliers/exports/csv?where=insee_com%20like%20%2712%25%27&delimiter=%3B", RAW / "fisc_12.csv", 45)
    with open(f_fisc, encoding="utf-8-sig", errors="replace") as f:
        rd = csv.DictReader(f, delimiter=";")
        cols_f = rd.fieldnames or []
        c_insee = next((x for x in cols_f if "insee" in x.lower() or "codgeo" in x.lower()), None)
        c_an = next((x for x in cols_f if x.lower() in ("exercice", "annee", "an")), None)
        c_tfb = next((x for x in cols_f if "tfb" in x.lower() and "tfnb" not in x.lower()), None)
        best_an = {}
        for row in rd:
            code, an, val_s = str(row.get(c_insee, "")).strip().zfill(5), str(row.get(c_an, "0")).strip(), str(row.get(c_tfb, "")).replace(",", ".").strip()
            if code in out and val_s:
                try:
                    val = float(val_s)
                    if an >= best_an.get(code, ""):
                        best_an[code] = an
                        out[code]["taux_tfb_pct"] = round(val * 100 if val < 1.5 else val, 2)
                except ValueError: pass
except Exception as e:
    print("  ! Fiscalité :", e)

try:
    print("[7/8] Délinquance communale (SSMSI)...")
    meta_s = json.loads(urllib.request.urlopen(urllib.request.Request("https://www.data.gouv.fr/api/1/datasets/58e53811c751df03df38f42d/", headers={"User-Agent": "Mozilla/5.0"}), timeout=30).read().decode("utf-8"))
    res_s = next((r for r in meta_s.get("resources", []) if "communal" in ((r.get("title") or "") + (r.get("url") or "")).lower() and (r.get("url") or "").lower().endswith((".parquet", ".csv.gz", ".csv"))), None)
    if res_s:
        ext = ".parquet" if res_s["url"].lower().endswith(".parquet") else (".csv.gz" if res_s["url"].lower().endswith(".csv.gz") else ".csv")
        f_ssmsi = dl(res_s["url"], RAW / f"ssmsi_com{ext}", 120)
        rsql = f"read_parquet('{f_ssmsi}')" if ext == ".parquet" else f"read_csv_auto('{f_ssmsi}', ignore_errors=true)"
        scols = [r[0] for r in con.execute(f"DESCRIBE SELECT * FROM {rsql}").fetchall()]
        cg = next(x for x in scols if "codgeo" in x.lower() or "code_commune" in x.lower())
        ca = next(x for x in scols if "annee" in x.lower() or "an" == x.lower())
        cf = next(x for x in scols if "fait" in x.lower())
        max_a = con.execute(f"SELECT MAX(CAST({ca} AS VARCHAR)) FROM {rsql}").fetchone()[0]
        for c, tot_f, nb_ok in con.execute(f"SELECT LPAD(CAST({cg} AS VARCHAR), 5, '0'), SUM(TRY_CAST({cf} AS DOUBLE)), COUNT(TRY_CAST({cf} AS DOUBLE)) FROM {rsql} WHERE CAST({cg} AS VARCHAR) LIKE '12%' AND CAST({ca} AS VARCHAR) = '{max_a}' GROUP BY 1").fetchall():
            if c in out and nb_ok > 0 and tot_f is not None and pops.get(c): out[c]["delinquance_1000_hab"] = round(tot_f / pops[c] * 1000.0, 1)
except Exception as e:
    print("  ! Délinquance :", e)

try:
    print("[8/8] Européennes 2024 et ancrage municipal...")
    BLOCS = {
        "EXG": "vote_extreme_gauche", "LO": "vote_extreme_gauche", "LFI": "vote_extreme_gauche", "FI": "vote_extreme_gauche", "UG": "vote_extreme_gauche", "NFP": "vote_extreme_gauche", "PCF": "vote_extreme_gauche", "COM": "vote_extreme_gauche",
        "SOC": "vote_gauche", "PS": "vote_gauche", "PP": "vote_gauche", "LUG": "vote_gauche", "DVG": "vote_gauche", "LDVG": "vote_gauche", "ECO": "vote_gauche", "LECO": "vote_gauche", "VEC": "vote_gauche", "EELV": "vote_gauche",
        "ENS": "vote_centre", "LENS": "vote_centre", "REM": "vote_centre", "LREM": "vote_centre", "MDM": "vote_centre", "HOR": "vote_centre", "DVC": "vote_centre", "LDVC": "vote_centre", "UDI": "vote_centre", "LCMD": "vote_centre",
        "LR": "vote_droite", "LLR": "vote_droite", "UMP": "vote_droite", "DVD": "vote_droite", "LDVD": "vote_droite",
        "RN": "vote_extreme_droite", "LRN": "vote_extreme_droite", "FN": "vote_extreme_droite", "REC": "vote_extreme_droite", "LREC": "vote_extreme_droite", "UXD": "vote_extreme_droite", "LUXD": "vote_extreme_droite", "EXD": "vote_extreme_droite",
    }
    meta_e = json.loads(urllib.request.urlopen(urllib.request.Request("https://www.data.gouv.fr/api/1/datasets/donnees-des-elections-agregees/", headers={"User-Agent": "Mozilla/5.0"}), timeout=30).read().decode("utf-8"))
    url_cand = next(r["url"] for r in meta_e["resources"] if (r.get("url") or "").endswith(".parquet") and "candidat" in (r.get("url") or "").lower())
    eu_com = {}
    for c, nu, vx in con.execute(f"SELECT LPAD(CAST(code_commune AS VARCHAR), 5, '0'), UPPER(TRIM(COALESCE(CAST(nuance AS VARCHAR), ''))), SUM(CAST(voix AS DOUBLE)) FROM read_parquet('{url_cand}') WHERE CAST(code_departement AS VARCHAR) IN ('12', '012') AND id_election = '2024_euro_t1' GROUP BY 1, 2").fetchall():
        eu_com.setdefault(c if c.startswith("12") else "12" + c[-3:], []).append((nu, vx or 0.0))
    for c, items in eu_com.items():
        tot_v = sum(v for _, v in items)
        if c in out and tot_v > 0:
            sc = {b: 0.0 for b in ("vote_extreme_gauche", "vote_gauche", "vote_centre", "vote_droite", "vote_extreme_droite")}
            for nu, vx in items:
                if nu in BLOCS: sc[BLOCS[nu]] = round(sc[BLOCS[nu]] + vx / tot_v * 100.0, 1)
            out[c]["euro2024"] = sc
    seen_m = set()
    for _, c, nu, _ in con.execute(f"SELECT id_election, LPAD(CAST(code_commune AS VARCHAR), 5, '0'), UPPER(TRIM(COALESCE(CAST(nuance AS VARCHAR), ''))), SUM(CAST(voix AS DOUBLE)) FROM read_parquet('{url_cand}') WHERE CAST(code_departement AS VARCHAR) IN ('12', '012') AND id_election IN ('2026_muni_t1', '2020_muni_t1') GROUP BY 1, 2, 3 ORDER BY id_election DESC, 4 DESC").fetchall():
        c5 = c if c.startswith("12") else "12" + c[-3:]
        if c5 in out and c5 not in seen_m and nu in BLOCS:
            out[c5]["bloc_municipal"] = BLOCS[nu]
            seen_m.add(c5)
except Exception as e:
    print("  ! Élections :", e)

OUT_FILE.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
print("SUCCÈS -> Fichier créé :", OUT_FILE, "| Rodez :", out.get("12202"))
