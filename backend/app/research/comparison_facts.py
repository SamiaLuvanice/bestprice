"""Contas da comparação feitas no código, porque o modelo às vezes inverte números."""

import re
from collections.abc import Callable
from decimal import Decimal

NUMBER = r"\d+(?:[.,]\d+)*"
# "G" maiúsculo fica de fora: em anúncios, costuma ser rede (5G) ou tamanho.
MASS = {"mg": Decimal("0.001"), "g": Decimal(1), "grama": Decimal(1), "gramas": Decimal(1),
        "kg": Decimal(1000), "Kg": Decimal(1000), "KG": Decimal(1000), "quilo": Decimal(1000), "quilos": Decimal(1000)}
VOLUME = {"ml": Decimal(1), "mL": Decimal(1), "ML": Decimal(1),
          "l": Decimal(1000), "L": Decimal(1000), "litro": Decimal(1000), "litros": Decimal(1000)}
MEASURES = (("Massas citadas", "g", MASS), ("Volumes citados", "ml", VOLUME))
MOBILE_NETWORK = re.compile(r"\b[2-6]\s?g\b")
# Embalagem múltipla ou faixa: a medida escrita não é o total do produto.
AMBIGUOUS = re.compile(
    rf"\d\s*[x×]\s*\d|{NUMBER}\s*[a-z]+\s*[x×]\s*\d|\b(?:kit|combo|pack|fardo)\b"
    rf"|\b\d+\s*(?:unidades|und?|pacotes|pe[çc]as|garrafas|latas|caixas|frascos)\b"
    rf"|\d\s*(?:-|–|a|ou|at[ée])\s*{NUMBER}\s*(?:mg|k?g|m?l|gramas?|quilos?|litros?)\b",
    re.IGNORECASE,
)


def _br(value: Decimal, pattern: str = ",f") -> str:
    return format(value, pattern).translate(str.maketrans(",.", ".,"))


def _number(text: str) -> Decimal | None:
    """Número em formato brasileiro ou com ponto decimal; None quando o texto é inválido."""
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:,\d+)?", text):
        return Decimal(text.replace(".", "").replace(",", "."))
    return Decimal(text) if re.fullmatch(r"\d+\.\d+", text) else None


def _measure(text: str, units: dict[str, Decimal]) -> tuple[Decimal, Decimal] | None:
    """(valor na unidade-base, fator da unidade escrita), só quando há uma única leitura possível."""
    if AMBIGUOUS.search(text):
        return None
    names = "|".join(sorted(units, key=len, reverse=True))
    found = {}
    for number, unit in re.findall(rf"(?<![\w.,])({NUMBER})\s*({names})\b(?!\s*/)", MOBILE_NETWORK.sub(" ", text)):
        value = _number(number)
        # "1.200 kg" pode ser 1,2 ou 1200.
        if not value or (units[unit] == 1000 and re.fullmatch(r"\d{1,3}\.\d{3}", number)):
            return None
        found[value * units[unit]] = units[unit]
    return next(iter(found.items())) if len(found) == 1 else None


def _ranking(values: dict[int, Decimal], show: Callable[[Decimal], str]) -> str:
    ordered = sorted(values.items(), key=lambda item: item[1])
    text, previous = "", None
    for position, value in ordered:
        if previous is not None:
            text += " = " if value == previous else " < "
        text += f"Produto {position} ({show(value)})"
        previous = value
    return text


def _missing(label: str, values: dict[int, Decimal], count: int) -> str:
    missing = [f"Produto {position}" for position in range(1, count + 1) if position not in values]
    return f" {label}: {', '.join(missing)}." if missing else ""


def _price_fact(products: list[dict]) -> list[str]:
    prices = {i: Decimal(p["price"]) for i, p in enumerate(products, 1) if p["price"] is not None}
    if len(prices) < 2:
        return []
    ranking = _ranking(prices, lambda value: f"R$ {_br(value, ',.2f')}")
    return [f"Preços informados, do menor para o maior: {ranking}." + _missing("Sem preço informado", prices, len(products))]


def _measure_fact(products: list[dict], label: str, base: str, units: dict[str, Decimal]) -> list[str]:
    read = {i: _measure(f"{p['name']}\n{p['details']}", units) for i, p in enumerate(products, 1)}
    found = {i: measure for i, measure in read.items() if measure}
    if len({factor for _, factor in found.values()}) < 2:
        return []
    values = {i: value for i, (value, _) in found.items()}
    ranking = _ranking(values, lambda value: f"{_br(value.normalize())} {base}")
    return [
        f"{label} nos dados, na mesma unidade: {ranking}. Compare só se forem da mesma característica."
        + _missing("Sem medida única", values, len(products))
    ]


def calculated_facts(products: list[dict]) -> list[str]:
    """Frases só com posições e números: nenhum texto da pessoa sai da área não confiável."""
    facts = _price_fact(products)
    for label, base, units in MEASURES:
        facts += _measure_fact(products, label, base, units)
    return facts
