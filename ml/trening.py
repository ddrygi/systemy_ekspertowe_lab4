import json
from pathlib import Path
import matplotlib.pyplot as plt
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.metrics import accuracy_score, classification_report
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder
from sklearn.tree import DecisionTreeClassifier, export_text, plot_tree

ML_DIR = Path(__file__).resolve().parent
SPLIT_PATH = ML_DIR / "podzial.json"
TXT_OUT = ML_DIR / "drzewo.txt"
PNG_OUT = ML_DIR / "drzewo.png"


def main():
    split = json.loads(SPLIT_PATH.read_text(encoding="utf-8"))
    df = pd.read_csv(ML_DIR.parent / split["plik_zrodlowy"])

    target = split["atrybut_docelowy"]
    features = split["cechy_wejsciowe"]

    train_idx = split["train_indices"]
    test_idx = split["test_indices"]

    X_train = df.loc[train_idx, features]
    y_train = df.loc[train_idx, target]
    X_test = df.loc[test_idx, features]
    y_test = df.loc[test_idx, target]

    num_cols = [c for c in features if pd.api.types.is_numeric_dtype(X_train[c])]
    cat_cols = [c for c in features if c not in num_cols]

    preprocessor = ColumnTransformer(
        transformers=[
            ("cat", OneHotEncoder(handle_unknown="ignore"), cat_cols),
        ],
        remainder="passthrough",
    )

    clf = DecisionTreeClassifier(
    criterion="gini",
    max_depth=4,
    min_samples_leaf=2,
    random_state=split.get("random_state", 42),
)
    pipe = Pipeline([
        ("prep", preprocessor),
        ("model", clf),
    ])

    pipe.fit(X_train, y_train)

    y_pred_train = pipe.predict(X_train)
    y_pred_test = pipe.predict(X_test)

    acc_train = accuracy_score(y_train, y_pred_train)
    acc_test = accuracy_score(y_test, y_pred_test)

    raw_names = list(pipe.named_steps["prep"].get_feature_names_out())
    feature_names = [n.removeprefix("cat__").removeprefix("remainder__") for n in raw_names]
    class_names = [str(c) for c in pipe.named_steps["model"].classes_]
    tree_rules = export_text(pipe.named_steps["model"], feature_names=feature_names)

    TXT_OUT.write_text(tree_rules, encoding="utf-8")

    fig, ax = plt.subplots(figsize=(16, 8), dpi=150)
    plot_tree(
        pipe.named_steps["model"],
        feature_names=feature_names,
        class_names=class_names,
        filled=True,
        rounded=True,
        ax=ax,
    )
    fig.tight_layout()
    fig.savefig(PNG_OUT)
    plt.close(fig)

    model = pipe.named_steps["model"]
    print(f"Kryterium: {model.criterion} | Glebokosc: {model.get_depth()} | Liczba lisci: {model.get_n_leaves()}")
    print(f"Accuracy (trening): {acc_train:.4f} | Accuracy (test): {acc_test:.4f}")
    print(f"Zapisano: {TXT_OUT}, {PNG_OUT}")
    print("\nRaport klasyfikacji (test):")
    print(classification_report(y_test, y_pred_test, zero_division=0))


if __name__ == "__main__":
    main()
