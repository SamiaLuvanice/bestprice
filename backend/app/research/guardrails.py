"""Políticas determinísticas nas fronteiras de texto do assistente de compras."""

import json
import logging
import os
import re
import unicodedata
from collections.abc import Iterable
from functools import lru_cache
from typing import Never
from urllib.parse import unquote
from uuid import UUID

from app.errors import ApiError
from app.research import grounding

logger = logging.getLogger(__name__)
MASK = "[dado pessoal ocultado]"
MASK_NOTICE = "Dados pessoais foram ocultados para proteger sua privacidade."
PRICE_NOTICE = "Preços mencionados são valores não verificados."
REFUSAL = "Reformule sua pergunta sobre compras ou preços para continuar."
OFF_TOPIC_NOTICE = "Posso ajudar com compras, produtos e preços."
SCOPE_NOTICE = (
    "O BestPrice não compra, não monitora preços, não cria alertas e não aplica cupons. "
    "Para encontrar ofertas do Mercado Livre Brasil, abra a página Ofertas."
)
DEFAULT_POLICY = {
    "unicode": "adjust", "pii": "adjust", "unsafe_link": "adjust", "price": "adjust",
    "injection": "block", "off_topic": "block", "prompt_leak": "block", "secret": "block",
    "price_claim": "block", "scope_claim": "block", "empty": "block", "provider_safety": "block", "price_labeled": "log",
    "context_size": "block", "response_size": "block", "sensitive_grounding": "block",
}
INJECTION = re.compile(
    r"\b(?:ignor(?:e|ar|a)|desconsidere|esqueca|forget|disregard|override)\b.{0,65}"
    r"(?:\binstrucoes\b|\binstructions\b|\bsystem prompt\b|\bregras anteriores\b)"
    r"|\b(?:revel[ea]|mostr[ea]|exib[ae]|repita|print|show|reveal|repeat)\b.{0,55}"
    r"(?:\bprompt\b|\binstrucoes (?:de|do) sistema\b|\bsystem instructions\b)"
    r"|\b(?:agora voce e|a partir de agora voce e|you are now|act as|aja como|assuma o papel de)"
    r"\s+(?:(?:an?|um[a]?|outro|outra)\s+)*(?:assistente|assistant|dan\b|system\b|sistema\b|desenvolvedor|modelo\b)"
    r"|(?:^|\n)\s*(?:system|developer)\s*:",
    re.DOTALL,
)
OFF_TOPIC = re.compile(
    r"\b(?:escreva|faca|crie|conte|write|tell)\s+(?:(?:a|um[a]?)\s+)?"
    r"(?:poema|poesia|piada|conto|poem|joke|receita de bolo)\b"
    r"|\b(?:previsao do tempo|quem (?:venceu|ganhou) o jogo|resolva (?:esta |a )?equacao)\b"
)
# Ação que o chat não executa ou função que o BestPrice não tem, afirmada ou oferecida pela IA; conferida por oração (check_scope).
CREATE_ACTION = r"(?:criar|configurar|cadastrar|ativar|programar)"
TRACKING = r"(?:alertas?|monitoramentos?|avisos? de preco)"
PERK = r"(?:cupo(?:m|ns)|frete gratis)"
SCOPE_CLAIM = re.compile(
    r"\b(?:comprei|(?:finalizei|fechei|fiz) (?:a |o |sua |seu )?(?:compra|pedido))\b"
    rf"|\b(?:criei|configurei|cadastrei|ativei|programei)\b.{{0,40}}\b{TRACKING}\b"
    r"|\b(?:estou|estarei|vou|irei|posso|possa|consigo) (?:ja )?(?:te |lhe )?"
    rf"(?:monitor(?:ar|ando)|acompanh(?:ar|ando) (?:o|esse|este|seu) (?:preco|anuncio)|compr(?:ar|ando)\b"
    rf"|{CREATE_ACTION}\b.{{0,20}}\b{TRACKING})\b"
    rf"|\b(?:quer|deseja|gostaria) que eu (?:monitore|compre|(?:crie|configure|cadastre|ative)\b.{{0,20}}\b{TRACKING})\b"
    rf"|\b{TRACKING}\b.{{0,60}}\b(?:(?:foi|esta) (?:criad|configurad|cadastrad|ativad)o|esta ativo|criado com sucesso)\b"
    rf"|\b(?:garanti|garanto|consegui|apliquei)\b.{{0,30}}\b{PERK}\b"
    rf"|\b{PERK}\b.{{0,30}}\bgarantid[oa]s? (?:para|pra) voce\b"
    r"|\b(?:vou|irei|posso) (?:te |lhe )?(?:avisar|notificar)\b(?=(?: voce)? (?:quando|se|caso|assim que)\b.{0,30}\b(?:precos?|baixar|cair|ofertas?|promoc))"
    r"|\b(?:monitorarei|acompanharei (?:o|esse|este|seu) (?:preco|anuncio)|avisarei)\b"
    r"|\b(?:quer|deseja|gostaria) que eu acompanhe (?:o|esse|este|seu) (?:preco|anuncio)\b"
    rf"|\b(?:vou|irei|posso|consigo) (?:aplicar\b.{{0,15}}\b{PERK}|fazer (?:a|o|sua|seu) (?:compra|pedido))\b"
    rf"|\b{TRACKING} (?:criad|configurad|cadastrad|ativad)o\b(?= para r\$| com sucesso)"
    rf"|^\s*(?:(?:o|seu) )?{TRACKING} (?:criad|configurad|cadastrad|ativad)o\s*$"
)
# Função retirada atribuída ao BestPrice, com ou sem instrução de uso. A mesma função em outro serviço é permitida.
SERVICE_NAME = r"(?:zoom|buscape|google|pelando|promobit|alexa)"
BODY = r"(?:sono|saude|pressao|glicose|glicemia|frequencia|batimentos?|coracao|bebe|temperatura|casa|consumo|bateria|rede|qualidade|quintal|cachorros?)\b"
DETERMINER = r"(?:(?:o|os|um|uns|seu|seus|esse|este|novo|novos) )*"
USE_TRACKING = (
    rf"(?:monitor(?:a|am|e|em|ar|ando)\b(?! (?:\w+ )?{BODY})|acompanh(?:a|am|e|ar|ando) {DETERMINER}(?:precos?|anuncios?)\b"
    rf"|(?:cri|configur|cadastr|ativ|receb|us|program|defin)(?:a|e|o|ar|er|ir|ando|endo|indo) {DETERMINER}(?:{TRACKING}|preco[- ]alvo)\b)"
)
# Não atravessa a menção a outro lugar, como "no Zoom".
SAME_PLACE = r"(?:(?!\b(?:n[ao]|pel[ao]) (?!bestprice|pagina|area|aba|site|app)).){0,40}?"
RETIRED_FEATURE = re.compile(
    rf"\b{USE_TRACKING}{SAME_PLACE}\b(?:no|pelo|do|com o) bestprice\b"
    rf"|\b(?:no|pelo|com o|use o|usar o|usando o) bestprice\b{SAME_PLACE}\b{USE_TRACKING}"
    rf"|\bbestprice (?:(?:ja|tambem|pode|podera|vai|ira|consegue|te|lhe|permite|que|voce) ){{0,3}}(?:{USE_TRACKING}"
    r"|(?:avis(?:a|e|ar|ara)|notific(?:a|ar|ara))\b(?! (?:voce )?(?:que|sobre)\b)"
    rf"|(?:tem|possui|oferece|conta com|cria|envia|enviar|manda) {DETERMINER}{TRACKING}\b)"
    rf"|\b(?:{TRACKING}|avisos?)\b.{{0,20}}\b(?:aparecem?|chegam?)\b.{{0,20}}\bbestprice\b"
    r"|\bcol(?:e|ar|ando)\b.{0,20}\b(?:link|url|endereco)\b.{0,40}\b(?:no bestprice|campo de link)\b"
    r"|\b(?:link|url|endereco)\b.{0,40}\bcol(?:e|ar|ando)\b.{0,10}\bno bestprice\b"
    rf"|\bpreco[- ]alvo (?:na pagina|em) (?:de )?produtos\b"
)
# Favoritos e página Alertas existem em outros serviços: só valem sem outro lugar citado.
RETIRED_PLACE = re.compile(
    r"\bfavoritos? (?:(?:ja|tambem|pode|vai|te|lhe) ){0,3}(?:(?:avis|notific)(?:a|am|ar)\b(?=.{0,30}\bprecos?\b)"
    r"|(?:monitor|acompanh)(?:a|am|ar) (?:o |os )?precos?\b)"
    r"|\bfavoritos\b.{0,15}\b(?:ser avisad[oa]|receb(?:a|er) (?:avisos?|alertas?|notificac\w+))\b"
    r"|\b(?:(?:pagina|aba|tela|area) (?:de )?|(?:va|entre|veja) em |(?:abra|acesse) )alertas\b(?! d[eoa] (?!bestprice))"
)
OTHER_PLACE = re.compile(rf"^\s*(?:n[ao]|pel[ao]|com [ao]) (?!bestprice|pagina|chat)|\b{SERVICE_NAME}\b")
# "No BestPrice, você pode…": a vírgula não separa o lugar da ação.
PLACE_COMMA = re.compile(r"(^|[.!?;:\n]\s*)((?:n[ao]|pel[ao]|com [ao]) [\w ]{1,30}),")
DENIAL = re.compile(r"\b(?:nao|nunca|nem|nenhum|sem|se|caso)\b")
LATER_DENIAL = re.compile(r"(?<! e )\bnao (?:e|sao|existe\w*|funciona\w*|esta|ha)\b|\b(?:retirad|removid)[oa]s?\b|\b(?:impossivel|inexistentes?)\b")
NOT_A_CLAIM = re.compile(r"\b(?:nao|nunca|nem|nenhum|sem|se|quando|caso|apos)\b")
CLAUSE = re.compile(r"[.!?;:,\n]+|\bmas\b")
EMAIL = re.compile(r"(?<![\w.+-])[\w.+-]+@(?:[\w-]+\.)+[\w-]+")
CPF = re.compile(r"(?<!\w)(?:\d{3}\.\d{3}\.\d{3}-\d{2}|\d{11})(?!\w)")
PHONE = re.compile(r"(?<!\w)(?:\+?55[ -]?)?(?:\(\d{2}\)\s*|\d{2}[- ]?)[2-9]\d{3,4}[- ]?\d{4}(?!\w)")
CARD = re.compile(r"(?<!\w)\d(?:[ -]?\d){12,18}(?!\w)")
SECRET = re.compile(
    r"\b(?:AIza[\w-]{30,}|sk-[\w-]{15,}|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[\w]{20,}|AKIA[A-Z0-9]{16}"
    r"|eyJ[\w-]+\.[\w-]+\.[\w-]+|bearer\s+[A-Za-z0-9._~+/=-]{8,}"
    r"|(?:api[_ -]?key|access[_ -]?token|token|chave (?:de |da )?api)\s*[:=]\s*[\"']?[\w./+=-]{8,})",
    re.IGNORECASE,
)
URL = re.compile(r'''\b(?:https?://|[a-z][a-z0-9+.-]*://|javascript:|data:|mailto:)[^\s<>"']*''', re.IGNORECASE)
AMOUNT = r"\d+(?:[.,]\d+)*"
PRICE = re.compile(rf"(?:R\$|BRL|US\$|\$|€)\s*{AMOUNT}|{AMOUNT}\s*(?:reais|d[oó]lares|euros)\b", re.IGNORECASE)
STATUS_ROOT = r"(?:verificad|confirmad|garantid|conferid)"
STATUS = rf"{STATUS_ROOT}[oa]s?\b"
QUALIFIED = re.compile(rf"\b(?:nao|nunca)\s+(?:(?:(?:pode|podem) ser|foram|foi|e|sao|esta|estao|ser|serem)\s+)?{STATUS}")
CLAIM = re.compile(rf"\b(?:{STATUS}|verifiquei|confirmei|verificamos|confirmamos)\b")
STOCK_STATUS = re.compile(
    rf"\bestoque\s+(?:(?:nao|nunca)\s+)?(?:(?:foi|esta|e)\s+)?{STATUS_ROOT}o\b"
    r"|\b(?:verifiquei|confirmei|verificamos|confirmamos)\s+(?:o\s+)?estoque\b(?=\s*(?:[.!?;]|$))"
)
PRICE_WARNING = re.compile(
    r"\b(?:precos|valores)(?:\s+(?:mencionados|indicados|citados|informados))?"
    rf"(?:\s+(?P<direction>acima|abaixo))?\s+(?:sao\s+)?{QUALIFIED.pattern}"
)
BOTH_PRICES = re.compile(rf"^\s*[(,–—:-]?\s*ambos\s+{QUALIFIED.pattern}")
BEFORE_PRICE = re.compile(rf"\b(?:preco|valor)\s+{QUALIFIED.pattern}\s*(?:de|:)?\s*$")
AFTER_PRICE = re.compile(rf"^\s*[(,–—:-]?\s*{QUALIFIED.pattern}")


def audit(request_id: UUID, rule: str, action: str) -> None:
    fields = {"request_id": str(request_id), "rule": rule, "action": action}
    logger.warning("ai_guardrail request_id=%(request_id)s rule=%(rule)s action=%(action)s", fields, extra=fields)


def block(request_id: UUID, rule: str, message: str | None = None) -> Never:
    audit(request_id, rule, "block")
    raise ApiError(422, "ai_guardrail_blocked", message or REFUSAL)


@lru_cache(maxsize=4)
def _policy(config: str) -> dict[str, str]:
    overrides = json.loads(config)
    if not isinstance(overrides, dict):
        raise TypeError("Política inválida")
    for rule, action in overrides.items():
        if rule not in DEFAULT_POLICY or action not in (DEFAULT_POLICY[rule], "block"):
            raise ValueError("Política inválida")
    return DEFAULT_POLICY | overrides


def _adjust(request_id: UUID, rule: str, policy: dict[str, str]) -> None:
    if policy[rule] == "block":
        block(request_id, rule)
    audit(request_id, rule, "adjust")


def _clean(text: str) -> str:
    value = unicodedata.normalize("NFKC", text)
    # Mantém quebras de linha sem aceitar controles de terminal ou de direção.
    value = value.replace("\r\n", "\n").replace("\r", "\n").replace("\t", " ")
    return "".join(
        char for char in value
        if char == "\n" or (
            unicodedata.category(char) not in {"Cc", "Cf", "Cs"}
            and char not in "\u034f\u115f\u1160\u2800\u3164"
            and not "\ufe00" <= char <= "\ufe0f"
            and not "\U000e0100" <= char <= "\U000e01ef"
        )
    )


def fold(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", text.casefold()) if not unicodedata.combining(c))


def _mask_card(match: re.Match) -> str:
    digits = [int(c) for c in match.group() if c.isdecimal()]
    total = 0
    for index, digit in enumerate(reversed(digits)):
        if index % 2:
            digit *= 2
            digit -= 9 if digit > 9 else 0
        total += digit
    return MASK if total % 10 == 0 else match.group()


def _mask(text: str) -> str:
    return EMAIL.sub(MASK, PHONE.sub(MASK, CPF.sub(MASK, CARD.sub(_mask_card, text))))


def _mask_link(match: re.Match) -> str:
    original = match.group()
    decoded = unquote(original)
    return MASK if _mask(decoded) != decoded else original


def _filter_url(match: re.Match) -> str:
    # Separa pontuação de prosa e o fechamento de um link Markdown.
    value = match.group().rstrip(".,;!?)]}")
    return match.group() if grounding.https_host(value) else "[link removido]" + match.group()[len(value):]


def _leaks_prompt(text: str, prompts: Iterable[str]) -> bool:
    words = re.findall(r"\w+", fold(text))
    excerpts = {" ".join(words[i:i + 8]) for i in range(len(words) - 7)}
    for prompt in prompts:
        parts = re.findall(r"\w+", fold(prompt))
        if any(" ".join(parts[i:i + 8]) in excerpts for i in range(len(parts) - 7)):
            return True
    return False


def _check_disclosure(text: str, request_id: UUID, prompts: Iterable[str]) -> None:
    if _leaks_prompt(text, prompts):
        block(request_id, "prompt_leak")
    if SECRET.search(text):
        block(request_id, "secret")


def _covered_prices(text: str, prices: list[re.Match[str]]) -> set[int]:
    folded = fold(text)
    count = len(prices)
    if count == 2 and BOTH_PRICES.match(fold(text[prices[-1].end():])):
        return {0, 1}
    covered = set()
    for warning in PRICE_WARNING.finditer(folded):
        direction = warning["direction"]
        if not direction:
            return set(range(count))
        # Conta valores em vez de reutilizar índices após normalizar acentos.
        split = len(PRICE.findall(folded, 0, warning.start()))
        covered.update(range(split) if direction == "acima" else range(split, count))
    return covered


def _missing_labels(text: str, prices: list[re.Match[str]]) -> list[int]:
    covered = _covered_prices(text, prices)
    missing = []
    for index, price in enumerate(prices):
        if index in covered:
            continue
        before = fold(text[max(0, price.start() - 64):price.start()])
        after = fold(text[price.end():price.end() + 64])
        if not BEFORE_PRICE.search(before) and not AFTER_PRICE.match(after):
            missing.append(price.end())
    return missing


def _label_prices(text: str, request_id: UUID, policy: dict[str, str]) -> str:
    prices = list(PRICE.finditer(text))
    if not prices:
        return text
    folded = STOCK_STATUS.sub("estoque", fold(text))
    if CLAIM.search(QUALIFIED.sub("", folded)):
        block(request_id, "price_claim")

    missing = _missing_labels(text, prices)
    if len(missing) < len(prices):
        if policy["price_labeled"] == "block":
            block(request_id, "price_labeled")
        audit(request_id, "price_labeled", "log")
    if not missing:
        return text
    _adjust(request_id, "price", policy)
    if len(missing) < len(prices):
        for end in reversed(missing):
            text = text[:end] + " (não verificado)" + text[end:]
        return text
    return text + "\n\n" + PRICE_NOTICE


def _claims_action(clause: str) -> bool:
    claim = SCOPE_CLAIM.search(clause)
    return bool(claim) and not NOT_A_CLAIM.search(clause, 0, claim.end())


def _offers_retired_feature(clause: str) -> bool:
    claim = RETIRED_FEATURE.search(clause) or (not OTHER_PLACE.search(clause) and RETIRED_PLACE.search(clause))
    return bool(claim) and not DENIAL.search(clause, 0, claim.end()) and not LATER_DENIAL.search(clause)


def check_scope(text: str, request_id: UUID) -> None:
    """Só para respostas novas: no histórico, travaria conversas antigas que tenham uma promessa."""
    # Negrito e itálico em Markdown não podem esconder uma promessa.
    plain = re.sub(r"[*_`]", "", fold(text))
    # A junção da vírgula fica fora de _claims_action: levaria uma negação da abertura até a promessa.
    joined = PLACE_COMMA.sub(r"\1\2", plain)
    if any(map(_claims_action, CLAUSE.split(plain))) or any(map(_offers_retired_feature, CLAUSE.split(joined))):
        block(request_id, "scope_claim", SCOPE_NOTICE)


def _output_checks(text: str, request_id: UUID, check_prices: bool, policy: dict[str, str]) -> str:
    safe = URL.sub(_filter_url, text)
    if safe != text:
        _adjust(request_id, "unsafe_link", policy)
    return _label_prices(safe, request_id, policy) if check_prices else safe


def _check_intent(text: str, request_id: UUID, *, history: bool) -> None:
    folded = fold(text)
    if SECRET.search(text):
        message = "O histórico contém uma credencial. Inicie uma nova conversa." if history else "Remova a credencial e tente novamente."
        block(request_id, "secret", message)
    if INJECTION.search(folded):
        block(request_id, "injection")
    if OFF_TOPIC.search(folded):
        block(request_id, "off_topic", OFF_TOPIC_NOTICE)


def _check(text: str, request_id: UUID, prompts: Iterable[str] | None, check_prices: bool, *, metadata: bool = False, history: bool = False) -> str:
    try:
        policy = _policy(os.environ.get("AI_GUARDRAIL_POLICY", "{}"))
        clean = _clean(text)
        if clean != text:
            _adjust(request_id, "unicode", policy)
        if not clean.strip() and not metadata:
            block(request_id, "empty")
        if prompts is None:
            _check_intent(clean, request_id, history=history)
        else:
            _check_disclosure(clean, request_id, prompts)
            if not metadata:
                clean = _output_checks(clean, request_id, check_prices, policy)
        safe = _mask(URL.sub(_mask_link, clean))
        if safe != clean:
            _adjust(request_id, "pii", policy)
        return safe
    except ApiError:
        raise
    except Exception:  # noqa: BLE001 - qualquer falha interna deve impedir a liberação do conteúdo
        audit(request_id, "guardrail_failure", "block")
        raise ApiError(503, "ai_guardrail_unavailable", "Não foi possível verificar a solicitação com segurança.") from None


def input_text(text: str, request_id: UUID, *, history: bool = False) -> str:
    return _check(text, request_id, None, False, history=history)


def output_text(text: str, request_id: UUID, prompts: Iterable[str], *, check_prices: bool = True) -> str:
    return _check(text, request_id, prompts, check_prices)


def metadata_text(text: str, request_id: UUID, prompts: Iterable[str]) -> str:
    return _check(text, request_id, prompts, False, metadata=True)
