import ast
import csv
import importlib
import itertools
import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
WIEDZA_DIR = BASE_DIR / "wiedza"
OUT_DIR = Path(__file__).resolve().parent
SEED = 42


def read_text_smart(path: Path) -> str:
    raw = path.read_bytes()
    for enc in ("utf-8-sig", "utf-8", "cp1250", "latin-1"):
        try:
            text = raw.decode(enc)
            if "Ã" not in text and "Ĺ" not in text:
                return text
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def load_baza():
    if not WIEDZA_DIR.exists():
        raise RuntimeError(f"Brak katalogu {WIEDZA_DIR}")

    preferred = WIEDZA_DIR / "moja_dziedzina.json"
    candidates = []
    if preferred.exists():
        candidates.append(preferred)
    for p in sorted(WIEDZA_DIR.glob("*.json")):
        if p != preferred and "bled" not in p.stem.lower() and "kawa" not in p.stem.lower():
            candidates.append(p)
    for p in sorted(WIEDZA_DIR.glob("*.json")):
        if p not in candidates:
            candidates.append(p)

    for p in candidates:
        obj = json.loads(read_text_smart(p))
        if isinstance(obj, dict) and "reguly" in obj and "atrybuty" in obj:
            return obj, p.name

    raise RuntimeError("Nie znaleziono w wiedza/ pliku JSON z kluczami 'atrybuty' i 'reguly'.")


def find_inference_callable():
    se_dir = BASE_DIR / "se"
    for py_file in sorted(se_dir.glob("*.py")):
        if py_file.name.startswith("__"):
            continue
        mod = importlib.import_module(f"se.{py_file.stem}")
        for name in ("wnioskuj_w_przod", "wnioskuj", "infer", "uruchom", "diagnozuj", "dobierz"):
            fn = getattr(mod, name, None)
            if callable(fn):
                return fn, f"se.{py_file.stem}.{name}"
    raise RuntimeError("Nie znaleziono funkcji wnioskujacej w se/.")


def sample_range(zakres):
    if not (isinstance(zakres, (list, tuple)) and len(zakres) >= 2):
        return []
    lo, hi = float(zakres[0]), float(zakres[1])
    candidates = [0.5, 2.0, 4.0, 8.0, 12.0, 18.0, 25.0, lo, hi]
    pts = sorted({v for v in candidates if lo <= v <= hi})
    return [int(v) if float(v).is_integer() else v for v in pts]


def extract_grid_and_target(baza):
    atrybuty = baza["atrybuty"]
    reguly = baza["reguly"]

    inferred = []
    for r in reguly:
        to_field = r.get("to")
        cand = to_field[0] if isinstance(to_field, list) and to_field else to_field
        if cand and str(cand) not in inferred:
            inferred.append(str(cand))

    cel_bazy = baza.get("cel")
    priority_targets = [
        cel_bazy,
        "srodek_transportu",
        "transport",
        "decyzja",
        "wynik",
    ]
    target = None
    for pt in priority_targets:
        if pt and (pt in atrybuty or pt in inferred):
            target = str(pt)
            break
    if not target:
        target = inferred[-1] if inferred else list(atrybuty.keys())[-1]

    print("ATRYBUTY:", list(atrybuty.keys()))
    print("WNIOSKOWANE:", inferred)
    print("CEL:", target) 
    inferred_set = set(inferred)
    grid = {}
    for attr_name, spec in atrybuty.items():
        if attr_name == target or attr_name in inferred_set:
            continue
        if isinstance(spec, dict):
            if spec.get("typ") == "wniosek":
                continue
            for k in ("wartosci", "domena", "opcje", "values", "choices"):
                if isinstance(spec.get(k), list) and spec[k]:
                    grid[attr_name] = spec[k]
                    break
            else:
                if "zakres" in spec:
                    pts = sample_range(spec["zakres"])
                    if pts:
                        grid[attr_name] = pts
        elif isinstance(spec, list) and spec:
            grid[attr_name] = spec

    if not grid:
        raise RuntimeError("Nie udalo sie odczytac domen cech wejsciowych z baza['atrybuty'].")

    return grid, target


def call_engine(fn, baza, facts):
    for args in ((baza, facts), (facts, baza), (facts,)):
        try:
            return fn(*args)
        except TypeError:
            continue
    return fn(baza, facts)


def extract_decision(result, facts, target):
    if isinstance(result, (tuple, list)) and result:
        result = result[0]

    if isinstance(result, str):
        s = result.strip()
        if s.startswith("{") and s.endswith("}"):
            try:
                result = ast.literal_eval(s)
            except Exception:
                pass

    if isinstance(result, dict):
        for key in (target, "srodek_transportu", "transport", "decyzja", "wynik", "cel", "moc"):
            val = result.get(key)
            if val is not None and not isinstance(val, dict):
                return val
        new_keys = [
            k for k, v in result.items()
            if k not in facts and v is not None and not isinstance(v, dict)
        ]
        if new_keys:
            return result[new_keys[-1]]
        return None
    return result


def main():
    baza, kb_file = load_baza()
    fn, fn_label = find_inference_callable()
    grid, target = extract_grid_and_target(baza)

    keys = list(grid.keys())
    combos = list(itertools.product(*(grid[k] for k in keys)))

    rows, gaps = [], []
    for idx, combo in enumerate(combos, start=1):
        facts = dict(zip(keys, combo))
        res = call_engine(fn, baza, dict(facts))
        dec = extract_decision(res, facts, target)
        if dec is None or str(dec).strip() == "":
            gaps.append({"id": idx, "fakty": facts, "surowy_wynik": str(res)})
            continue
        row = {"sample_id": idx, **facts, target: str(dec), "label_source": "rule_engine"}
        rows.append(row)

    fieldnames = ["sample_id"] + keys + [target, "label_source"]
    with (OUT_DIR / "dane.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)

    (OUT_DIR / "luki.json").write_text(json.dumps(gaps, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT_DIR / "metadane.json").write_text(
        json.dumps(
            {
                "baza_wiedzy": kb_file,
                "silnik": fn_label,
                "atrybut_docelowy": target,
                "seed": SEED,
                "sposob_probkowania": "pelna_siatka_kombinacji",
                "szum_etykiet": "brak",
                "liczba_kombinacji": len(combos),
                "liczba_wierszy": len(rows),
                "liczba_luk": len(gaps),
                "cechy": keys,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"Baza: {kb_file} | Cel: {target} | Wierszy: {len(rows)}/{len(combos)} | Luk: {len(gaps)}")


if __name__ == "__main__":
    main()
