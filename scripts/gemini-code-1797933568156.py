import pandas as pd
from pathlib import Path

p = Path("data.csv")
print("size:", p.stat().st_size)
with p.open("r", encoding="utf-8", errors="replace") as f:
    for i in range(15):
        line = f.readline()
        if not line:
            break
        print(f"{i}: {line[:300]}")

for sep in [",", ";", "\t", "|"]:
    try:
        df = pd.read_csv(p, sep=sep, nrows=5, dtype=str)
        if df.shape[1] > 1:
            print(f"\n--- sep={sep!r}, shape={df.shape}, cols={list(df.columns)} ---")
            print(df.head(2))
            break
    except Exception as e:
        pass