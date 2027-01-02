"""Interpretazione delle quantità di inventario in pezzi, colli e pedane."""
import re

MAX_INT = 2_147_483_647


def parse_quantity(expression, cpp=1, ppc=1):
    if not isinstance(expression, str) or not expression.strip():
        raise ValueError("Inserisci la quantità.")
    total = pallets = boxes = units = 0
    sizes, packs = set(), set()
    for term in expression.split("+"):
        factors = re.split(r"[xX×*]", term.strip())
        if len(factors) > 3 or not all(re.fullmatch(r"[0-9]+", f.strip()) for f in factors):
            raise ValueError("Usa numeri interi, x o * e +. Completa ogni termine.")
        digits = [f.strip().lstrip("0") or "0" for f in factors]
        if any(len(n) > 10 for n in digits):
            raise ValueError("Totale superiore a 2147483647 pezzi.")
        values = [int(n) for n in digits]
        if any(n < 1 or n > MAX_INT for n in values):
            raise ValueError("Usa solo quantità e fattori positivi entro 2147483647.")
        if len(values) == 1:
            units += values[0]
            total += values[0]
        elif len(values) == 2:
            boxes += values[0]
            packs.add(values[1])
            total += values[0] * values[1]
        else:
            pallets += values[0]
            sizes.add(values[1])
            packs.add(values[2])
            total += values[0] * values[1] * values[2]
        if total > MAX_INT:
            raise ValueError("Totale superiore a 2147483647 pezzi.")

    def coefficient(found, default):
        if len(found) > 1:
            return None  # I valori diversi restano nella formula.
        if found:
            return next(iter(found))
        return default if isinstance(default, int) and 1 <= default <= MAX_INT else 1

    return dict(formula_quantita=expression.strip(), quantita_inserita=total,
                num_pedane=pallets, num_cartoni=boxes, num_pezzi_sciolti=units,
                cpp=coefficient(sizes, cpp), ppc=coefficient(packs, ppc))
