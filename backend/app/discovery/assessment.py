"""Avaliação do preço de uma oferta (spec 0088): queda, mínimo observado e desconto da fonte.

Regras puras: a oferta, a série comparável dela e o instante entram por parâmetro. Nada é gravado
e nenhum modelo de IA participa.
"""

import uuid
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import NamedTuple

from app.discovery.models import DiscoveryOffer

# Fontes com direito a histórico e cálculos derivados. Fora da lista, só o preço atual (spec 0083).
HISTORY_SOURCES = frozenset({"synthetic"})
HUNDREDTH = Decimal("0.01")
BRAZILIAN_SEPARATORS = str.maketrans(",.", ".,")
# A base é só esta: a frase não pode sugerir o anúncio inteiro nem preços com cupom ou Pix.
BASE_SCOPE = "sem condições para este vendedor e variante"
CONDITIONS = {"coupon": "cupom", "pix": "pagamento por Pix", "personal": "benefício pessoal"}


class PricePoint(NamedTuple):
    observed_at: datetime
    price: Decimal


@dataclass(frozen=True)
class Coverage:
    """Período observado. O registro guarda mudanças, então não prova ausência de lacunas."""

    starts_at: datetime
    ends_at: datetime


@dataclass(frozen=True)
class SourceDiscount:
    """O que a fonte anuncia. Nunca entra na comparação com preços observados."""

    reference_price: Decimal
    amount: Decimal
    percentage: Decimal


@dataclass(frozen=True)
class Assessment:
    offer_id: uuid.UUID
    reasons: tuple[str, ...]
    explanation: str
    comparable_price: Decimal | None = None
    previous_price: Decimal | None = None
    previous_low: Decimal | None = None
    absolute_change: Decimal | None = None
    percentage_change: Decimal | None = None
    low_difference: Decimal | None = None
    changed_at: datetime | None = None
    coverage: Coverage | None = None
    source_discount: SourceDiscount | None = None


def history_allowed(source: str) -> bool:
    return source in HISTORY_SOURCES


def _percentage(part: Decimal, base: Decimal) -> Decimal:
    # Somar zero troca "-0.00" por "0.00".
    return (part / base * 100).quantize(HUNDREDTH, rounding=ROUND_HALF_UP) + Decimal("0.00")


def _brl(value: Decimal) -> str:
    return "R$ " + f"{value:,.2f}".translate(BRAZILIAN_SEPARATORS)


def _exclusion(offer: DiscoveryOffer, now: datetime) -> tuple[str, str] | None:
    """Motivo e texto do que impede a comparação. O primeiro aplicável vale."""
    if offer.expires_at <= now:
        return "expired", "Oferta vencida. O preço anunciado não está mais em vigor."
    if offer.condition != "none":
        requirement = CONDITIONS.get(offer.condition, "condição especial")
        return "conditional", f"Preço válido só com {requirement}. Não comparamos com outros preços observados."
    if (
        not offer.available or offer.shipping == "unknown" or offer.currency != "BRL"
        or offer.listing_id == offer.catalog_id
    ):
        return "ambiguous_context", "O contexto deste preço não permite compará-lo com outros observados."
    return None


def _source_discount(offer: DiscoveryOffer) -> SourceDiscount | None:
    reference = offer.reference_price
    if reference is None or reference <= offer.price:
        return None
    amount = reference - offer.price
    return SourceDiscount(reference, amount, _percentage(amount, reference))


def _split_series(offer: DiscoveryOffer, series: Sequence[PricePoint]) -> tuple[list[PricePoint], list[PricePoint]] | None:
    """Separa a base (antes do preço atual) da sequência final do preço atual. Nulo se não confiável."""
    # Pontos posteriores à oferta lida vêm de um lote confirmado entre as duas leituras.
    known = sorted(point for point in series if point.observed_at <= offer.last_observed_at)
    if not known or known[-1].price != offer.price or any(point.price <= 0 for point in known):
        return None
    start = len(known)
    while start and known[start - 1].price == offer.price:
        start -= 1
    return known[:start], known[start:]


def _change_text(change: Decimal, percentage: Decimal, previous: Decimal) -> str:
    # Arredondado, "0,00%" negaria a mudança e "100,00% menor" sugeriria preço zero: mostra o valor.
    misleading = percentage in (0, -100)
    size = _brl(abs(change)) if misleading else f"{abs(percentage)}%".replace(".", ",")
    direction = "menor" if change < 0 else "maior"
    return f"Preço {size} {direction} que o anterior comparável, de {_brl(previous)}."


def _low_position(difference: Decimal) -> tuple[str, str]:
    if difference < 0:
        return "new_low", f"É o menor já observado {BASE_SCOPE}."
    if difference == 0:
        return "equals_low", f"É igual ao menor já observado {BASE_SCOPE}."
    return "above_low", f"Está {_brl(difference)} acima do menor já observado {BASE_SCOPE}."


def _compare(offer: DiscoveryOffer, series: Sequence[PricePoint]) -> Assessment:
    result = Assessment(
        offer.id, ("incomplete_history",), "O histórico guardado não permite comparar este preço.",
        comparable_price=offer.price,
    )
    split = _split_series(offer, series)
    if split is None:
        return result
    base, current = split
    coverage = Coverage((base or current)[0].observed_at, offer.last_observed_at)
    if not base:
        return replace(
            result, reasons=("no_previous_price",), coverage=coverage,
            explanation=f"Ainda não observamos outro preço {BASE_SCOPE}.",
        )
    previous, low = base[-1].price, min(point.price for point in base)
    change = offer.price - previous
    percentage = _percentage(change, previous)
    position, position_text = _low_position(offer.price - low)
    return replace(
        result,
        reasons=("price_drop" if change < 0 else "price_increase", position),
        explanation=f"{_change_text(change, percentage, previous)} {position_text}",
        previous_price=previous, previous_low=low,
        absolute_change=change, percentage_change=percentage, low_difference=offer.price - low,
        changed_at=current[0].observed_at, coverage=coverage,
    )


def assess(offer: DiscoveryOffer, series: Sequence[PricePoint], now: datetime) -> Assessment:
    """Avalia uma oferta contra a série comparável dela mesma, no instante `now`."""
    allowed = history_allowed(offer.source)
    exclusion = _exclusion(offer, now)
    if exclusion is not None:
        reason, explanation = exclusion
        result = Assessment(offer.id, (reason,), explanation)
    elif not allowed:
        result = Assessment(
            offer.id, ("history_not_allowed",), "A fonte não autoriza comparar este preço com o histórico.",
            comparable_price=offer.price,
        )
    else:
        result = _compare(offer, series)
    # Calcular o desconto também é um uso derivado, então segue a mesma autorização.
    discount = _source_discount(offer) if allowed and "expired" not in result.reasons else None
    if discount is None:
        return result
    return replace(result, reasons=(*result.reasons, "source_discount"), source_discount=discount)


def _opportunity_order(assessment: Assessment) -> tuple[bool, Decimal, float, uuid.UUID]:
    return (
        "new_low" not in assessment.reasons,
        assessment.percentage_change,  # negativo: a maior queda vem primeiro
        -assessment.changed_at.timestamp(),
        assessment.offer_id,
    )


def rank_opportunities(assessments: Iterable[Assessment]) -> list[Assessment]:
    """Só quedas comparáveis: novo mínimo, maior queda publicada, mudança recente e identificador."""
    return sorted((item for item in assessments if "price_drop" in item.reasons), key=_opportunity_order)
