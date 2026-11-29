import json
from pathlib import Path
import pandas as pd
from sklearn.model_selection import train_test_split

ML_DIR = Path(__file__).resolve().parent
DATA_PATH = ML_DIR / "dane.csv"
META_PATH = ML_DIR / "metadane.json"
OUT_PATH = ML_DIR / "podzial.json"
EXCLUDED_COLS = {"sample_id", "label_source"}


def main():
    df = pd.read_csv(DATA_PATH)
    meta = json.loads(META_PATH.read_text(encoding="utf-8")) if META_PATH.exists() else {}

    target = meta.get("atrybut_docelowy") or df.columns[-1]
    features = meta.get("cechy") or [
        c for c in df.columns if c != target and c not in EXCLUDED_COLS
    ]
    features = [c for c in features if c in df.columns and c != target and c not in EXCLUDED_COLS]

    # Brak przecieku informacji: podzial wykonujemy przed jakimkolwiek dopasowaniem
    # (kodowaniem cech, skalowaniem, uczeniem drzewa) na podstawie samych indeksow.
    class_counts = df[target].value_counts()
    can_stratify = class_counts.min() >= 2 and len(df) * 0.2 >= df[target].nunique()

    stratify_arg = df[target] if can_stratify else None
    train_idx, test_idx = train_test_split(
        df.index.tolist(),
        test_size=0.2,
        random_state=42,
        stratify=stratify_arg,
    )

    podzial = {
        "plik_zrodlowy": "ml/dane.csv",
        "atrybut_docelowy": target,
        "cechy_wejsciowe": features,
        "test_size": 0.2,
        "random_state": 42,
        "stratify": bool(can_stratify),
        "liczba_rekordow": int(len(df)),
        "liczba_trening": int(len(train_idx)),
        "liczba_test": int(len(test_idx)),
        "klasy_trening": df.loc[train_idx, target].value_counts().to_dict(),
        "klasy_test": df.loc[test_idx, target].value_counts().to_dict(),
        "train_indices": sorted(int(i) for i in train_idx),
        "test_indices": sorted(int(i) for i in test_idx),
    }

    OUT_PATH.write_text(json.dumps(podzial, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Zapisano {OUT_PATH}")
    print(f"Cechy: {features}")
    print(f"Rekordy: {len(df)} | Trening: {len(train_idx)} | Test: {len(test_idx)} | Stratify: {can_stratify}")


if __name__ == "__main__":
    main()
