
import json
from pathlib import Path

import pandas as pd
from sklearn.model_selection import StratifiedGroupKFold

ML_DIR = Path(__file__).resolve().parent
DATA_PATH = ML_DIR / "dane.csv"
META_PATH = ML_DIR / "metadane.json"
OUT_PATH = ML_DIR / "podzial.json"

EXCLUDED_COLS = {"sample_id", "label_source"}


def main():
    df = pd.read_csv(DATA_PATH)
    meta = json.loads(META_PATH.read_text(encoding="utf-8"))

    target = meta["atrybut_docelowy"]
    features = [
        c for c in meta["cechy"]
        if c in df.columns and c != target and c not in EXCLUDED_COLS
    ]

    if not features:
        raise ValueError("Brak cech wejściowych.")

    # Identyczne kombinacje cech wejściowych otrzymują ten sam identyfikator grupy.
    groups = df.groupby(features, sort=False, dropna=False).ngroup()

    # Pięciokrotny podział stratyfikowany z zachowaniem całych grup.
    splitter = StratifiedGroupKFold(
        n_splits=5,
        shuffle=True,
        random_state=42,
    )

    splits = list(splitter.split(df[features], df[target], groups))

    # Wybieramy podział zbliżony do 80% treningu i 20% testu,
    # zachowując możliwie dobry rozkład klas.
    best_split = None
    best_score = float("inf")

    for train_idx, test_idx in splits:
        test_ratio = len(test_idx) / len(df)

        train_dist = (
            df.iloc[train_idx][target].value_counts(normalize=True)
        )
        test_dist = (
            df.iloc[test_idx][target].value_counts(normalize=True)
        )

        all_classes = df[target].unique()
        distribution_error = sum(
            abs(train_dist.get(c, 0) - test_dist.get(c, 0))
            for c in all_classes
        )

        score = abs(test_ratio - 0.2) + distribution_error

        if score < best_score:
            best_score = score
            best_split = (train_idx, test_idx)

    train_idx, test_idx = best_split

    train_groups = set(groups.iloc[train_idx])
    test_groups = set(groups.iloc[test_idx])

    if train_groups & test_groups:
        raise RuntimeError("Wykryto przeciek grup między treningiem i testem.")

    podzial = {
        "plik_zrodlowy": "ml/dane.csv",
        "atrybut_docelowy": target,
        "cechy_wejsciowe": features,
        "metoda": "StratifiedGroupKFold",
        "n_splits": 5,
        "test_size_docelowy": 0.2,
        "random_state": 42,
        "liczba_rekordow": len(df),
        "liczba_grup": int(groups.nunique()),
        "liczba_grup_trening": int(len(train_groups)),
        "liczba_grup_test": int(len(test_groups)),
        "liczba_trening": len(train_idx),
        "liczba_test": len(test_idx),
        "klasy_trening": df.iloc[train_idx][target].value_counts().to_dict(),
        "klasy_test": df.iloc[test_idx][target].value_counts().to_dict(),
        "train_indices": sorted(int(i) for i in train_idx),
        "test_indices": sorted(int(i) for i in test_idx),
    }

    OUT_PATH.write_text(
        json.dumps(podzial, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print(f"Zapisano: {OUT_PATH}")
    print(f"Metoda: {podzial['metoda']}")
    print(f"Cechy: {features}")
    print(f"Grupy: {len(train_groups)} trening / {len(test_groups)} test")
    print(f"Rekordy: {len(train_idx)} trening / {len(test_idx)} test")
    print("\nKlasy treningowe:")
    print(podzial["klasy_trening"])
    print("\nKlasy testowe:")
    print(podzial["klasy_test"])


if __name__ == "__main__":
    main()
