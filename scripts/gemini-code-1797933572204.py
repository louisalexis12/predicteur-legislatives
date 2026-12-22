import json, pandas as pd
from pathlib import Path

df = pd.read_csv("data.csv", sep=";", skiprows=2, dtype=str)
df["Code"] = df["Code"].str.strip()
df_12 = df[df["Code"].str.startswith("12", na=False)].copy()
print("Total lignes:", len(df), "| Communes 12:", len(df_12))
print("Colonnes:", list(df_12.columns))
print(df_12.head(10).to_string(index=False))

out = {
    row["Code"].zfill(5): {
        "libelle": row["Libellé"].strip() if pd.notna(row["Libellé"]) else ""
    }
    for _, row in df_12.iterrows()
}
Path("indicateurs_supplementaires_12.json").write_text(
    json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8"
)
print("JSON généré, taille (octets):", Path("indicateurs_supplementaires_12.json").stat().st_size)