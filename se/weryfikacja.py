"""Weryfikacja bazy wiedzy (odpowiednik programu Cake z pakietu SPHINX) — do uzupełnienia na spotkaniu 3.
Uruchom: python se/weryfikacja.py wiedza/kawa_z_bledami.json
"""
import sys
from pathlib import Path

from silnik import OPERATORY, wczytaj_baze


def weryfikuj(baza):
    """Zwraca listę (poziom, komunikat); poziom to 'BŁĄD' albo 'UWAGA'."""
    raport = []
    atrybuty = baza["atrybuty"]
    reguly = baza["reguly"]

    # Test 1 (gotowy): powtórzone identyfikatory reguł
    ids = [r["id"] for r in reguly]
    for id_ in sorted({i for i in ids if ids.count(i) > 1}):
        raport.append(("BŁĄD", f"Powtórzony identyfikator reguły {id_}"))

    # Test 2 (gotowy): niezadeklarowane atrybuty i nieznane operatory w warunkach
    for r in reguly:
        for atr, op, wart in r["jesli"]:
            if atr not in atrybuty:
                raport.append(("BŁĄD", f"{r['id']}: niezadeklarowany atrybut '{atr}'"))
            if op not in OPERATORY:
                raport.append(("BŁĄD", f"{r['id']}: nieznany operator '{op}'"))

    # TODO 3: wartości spoza dziedziny — dla atrybutów z listą "wartosci"
    #         sprawdź warunki z operatorem == lub != (BŁĄD).
    for r in reguly:
        for atr, op, wart in r["jesli"]:
            if atr in atrybuty and op in ("==", "!="):
                dziedzina = atrybuty[atr].get("wartosci")
                if dziedzina is not None and wart not in dziedzina:
                    raport.append(
                        ("BŁĄD", f"{r['id']}: wartość '{wart}' spoza dziedziny '{atr}'")
                    )

    # TODO 4: nieużywane atrybuty wejściowe (typ inny niż "wniosek", nieobecne w żadnym warunku)
    #         oraz nieużywane wartości atrybutów typu "wybor" (UWAGA).
    uzyte_atrybuty = {
        atr
        for r in reguly
        for atr, _, _ in r["jesli"]
        if atr in atrybuty
    }
    for nazwa, opis in atrybuty.items():
        if opis.get("typ") != "wniosek" and nazwa not in uzyte_atrybuty:
            raport.append(
                ("UWAGA", f"Atrybut '{nazwa}' nie jest używany w żadnej regule")
            )

    uzyte_wartosci_wybor = {
        (atr, wart)
        for r in reguly
        for atr, op, wart in r["jesli"]
        if atr in atrybuty
        and atrybuty[atr].get("typ") == "wybor"
        and op in ("==", "!=")
    }
    for nazwa, opis in atrybuty.items():
        if opis.get("typ") == "wybor":
            for wart in opis.get("wartosci", []):
                if (nazwa, wart) not in uzyte_wartosci_wybor:
                    raport.append(
                        ("UWAGA", f"Wartość '{wart}' atrybutu '{nazwa}' nieużywana")
                    )

    # TODO 5: warunek niemożliwy do spełnienia — warunek atr == wart, gdzie atr jest typu "wniosek",
    #         a żadna reguła nie ma wniosku ["atr", "wart"] (BŁĄD).
    wytwarzane = {tuple(r["to"]) for r in reguly if "to" in r and len(r["to"]) == 2}
    for r in reguly:
        for atr, op, wart in r["jesli"]:
            if (
                atr in atrybuty
                and atrybuty[atr].get("typ") == "wniosek"
                and op == "=="
                and (atr, wart) not in wytwarzane
            ):
                raport.append(
                    (
                        "BŁĄD",
                        f"{r['id']}: warunek {atr} == '{wart}' nigdy niespełniony",
                    )
                )

    # TODO 6: porównaj każdą parę reguł (warunki zamień na zbiory krotek: {tuple(w) for w in r["jesli"]}):
    #   - te same warunki i ten sam wniosek       -> duplikat (UWAGA)
    #   - te same warunki, inna wartość wniosku   -> sprzeczność (BŁĄD)
    #   - ten sam wniosek, warunki A ⊂ warunki B  -> B jest pochłaniana przez A (UWAGA)
    for i in range(len(reguly)):
        for j in range(i + 1, len(reguly)):
            r1, r2 = reguly[i], reguly[j]
            wa = {tuple(w) for w in r1["jesli"]}
            wb = {tuple(w) for w in r2["jesli"]}
            to1 = tuple(r1["to"])
            to2 = tuple(r2["to"])

            if wa == wb:
                if to1 == to2:
                    raport.append(
                        ("UWAGA", f"{r1['id']} i {r2['id']} są identyczne (duplikat)")
                    )
                else:
                    raport.append(
                        (
                            "BŁĄD",
                            f"{r1['id']} i {r2['id']} są sprzeczne: te same warunki",
                        )
                    )
            elif to1 == to2:
                if wa < wb:
                    raport.append(
                        (
                            "UWAGA",
                            f"{r2['id']} jest pochłaniana przez {r1['id']} (zbędna)",
                        )
                    )
                elif wb < wa:
                    raport.append(
                        (
                            "UWAGA",
                            f"{r1['id']} jest pochłaniana przez {r2['id']} (zbędna)",
                        )
                    )

    # TODO 7: cel główny baza["cel"] musi być wnioskiem co najmniej jednej reguły (BŁĄD).
    cel = baza.get("cel")
    if not any(r.get("to", [None])[0] == cel for r in reguly):
        raport.append(
            ("BŁĄD", f"Cel główny '{cel}' nie jest wnioskiem żadnej reguły")
        )

    return raport


if __name__ == "__main__":
    plik = (
        sys.argv[1]
        if len(sys.argv) > 1
        else Path(__file__).parent.parent / "wiedza" / "kawa.json"
    )
    wyniki = weryfikuj(wczytaj_baze(plik))
    if not wyniki:
        print("Baza wiedzy nie zawiera wykrytych problemów.")
    for poziom, komunikat in wyniki:
        print(f"[{poziom}] {komunikat}")
    print(
        f"\nZnaleziono: {len(wyniki)} (w kawa_z_bledami.json jest 10 problemów do wykrycia)"
    )