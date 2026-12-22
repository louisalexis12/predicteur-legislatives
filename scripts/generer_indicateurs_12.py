import csv
import json
import zipfile
from collections import defaultdict
from pathlib import Path
from statistics import median


def to_float(val):
    if val is None:
        return None
    s = str(val).strip().replace(" ", "").replace(",", ".")
    if not s or s.lower() in {"s", "nd", "na", "nan", "ns", "xxxx", ""}:
        return None
    try:
        return float(s)
    except ValueError:
        return None


def main():
    out_path = Path("docs/indicateurs_supplementaires_12.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)

    data = {}

    # 1. Référentiel communal (Aveyron 12)
    data_csv = Path("data.csv")
    if data_csv.exists():
        lines = data_csv.read_text(encoding="utf-8-sig", errors="replace").splitlines()
        header_idx = next((i for i, l in enumerate(lines) if "Code;" in l or l.startswith("Code")), 0)
        for row in csv.DictReader(lines[header_idx:], delimiter=";"):
            code = str(row.get("Code") or "").strip().zfill(5)
            if code.startswith("12"):
                data[code] = {"libelle": str(row.get("Libellé") or "").strip()}

    # 2. INSEE 2022 (couples, familles, ménages)
    insee_zip = Path("data_sources/base-ic-couples-familles-menages-2022_csv.zip")
    if insee_zip.exists():
        men_tot, men_seuls, fam_mono = defaultdict(float), defaultdict(float), defaultdict(float)
        with zipfile.ZipFile(insee_zip, "r") as zf:
            csv_name = next(
                n for n in zf.namelist()
                if n.lower().endswith(".csv") and "meta" not in n.lower()
            )
            with zf.open(csv_name) as raw:
                reader = csv.DictReader((l.decode("utf-8-sig", errors="replace") for l in raw), delimiter=";")
                cols = reader.fieldnames or []
                col_men = next((c for c in cols if c.endswith("_MEN") and c.startswith(("P22", "C22", "P21"))), None)
                col_seul = next((c for c in cols if "MEN_SEUL" in c.upper()), None)
                col_mono = next((c for c in cols if "MONO" in c.upper()), None)
                for row in reader:
                    code = str(row.get("COM") or row.get("CODGEO") or "").strip().zfill(5)
                    if not code.startswith("12"):
                        continue
                    v_men = to_float(row.get(col_men)) if col_men else None
                    v_seul = to_float(row.get(col_seul)) if col_seul else None
                    v_mono = to_float(row.get(col_mono)) if col_mono else None
                    if v_men is not None:
                        men_tot[code] += v_men
                    if v_seul is not None:
                        men_seuls[code] += v_seul
                    if v_mono is not None:
                        fam_mono[code] += v_mono
        for code, tot in men_tot.items():
            if tot > 0:
                entry = data.setdefault(code, {})
                entry["taux_menages_seuls_pct"] = round((men_seuls[code] / tot) * 100.0, 2)
                entry["taux_familles_monoparentales_pct"] = round((fam_mono[code] / tot) * 100.0, 2)

    # 3. DVF 2026 S1 (prix médian €/m²)
    dvf_zip = Path("data_sources/valeursfoncieres-2026-s1.txt.zip")
    if dvf_zip.exists():
        prix_par_com = defaultdict(list)
        with zipfile.ZipFile(dvf_zip, "r") as zf:
            txt_name = next(n for n in zf.namelist() if n.lower().endswith(".txt"))
            with zf.open(txt_name) as raw:
                reader = csv.DictReader((l.decode("latin-1", errors="replace") for l in raw), delimiter="|")
                for row in reader:
                    if (row.get("Code departement") or "").strip() != "12":
                        continue
                    if (row.get("Nature mutation") or "").strip() != "Vente":
                        continue
                    com = "12" + str(row.get("Code commune") or "").strip().zfill(3)
                    val = to_float(row.get("Valeur fonciere"))
                    surf = to_float(row.get("Surface reelle bati"))
                    if val and surf and surf >= 9:
                        pm2 = val / surf
                        if 200 <= pm2 <= 15000:
                            prix_par_com[com].append(pm2)
        for com, vals in prix_par_com.items():
            if vals:
                data.setdefault(code := com, {})["prix_immo_m2_eur"] = int(round(median(vals)))

    out_path.write_text(json.dumps(dict(sorted(data.items())), ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"OK : {len(data)} communes écrites dans {out_path}")


if __name__ == "__main__":
    main()
