"""Perguntas sobre o BestPrice com resposta fixa: a IA não conhece as regras do produto."""

import re

from app.research.guardrails import URL, fold

# Mensagem maior ou com mais de uma pergunta vai para a IA, para nada ficar sem resposta.
MAX_QUESTION_CHARS = 120

HOW_TO_TRACK = (
    "Abra o anúncio no Mercado Livre, copie o endereço completo da página e cole no campo de link do BestPrice. "
    "Depois, abra o produto em Produtos e defina o preço-alvo para criar o alerta. Eu não faço isso pelo chat."
)
LINK_REFUSED = (
    "O BestPrice aceita o endereço completo de um anúncio do Mercado Livre Brasil. Links curtos, de busca, de categoria "
    "ou de ofertas não funcionam. Abra o anúncio, copie o endereço da página e cole de novo. Se o erro continuar com o "
    "endereço completo, a consulta ao Mercado Livre pode estar indisponível: tente mais tarde."
)
PRICE_MISSING = (
    "Não. Preço ausente não é preço zero: quer dizer que o BestPrice não tem um valor válido para mostrar agora. "
    "Por aqui não consigo saber o motivo. Confira o valor no próprio anúncio do Mercado Livre."
)
ALERT_MISSING = (
    "Não consigo ver seus alertas pelo chat. Abra o produto no BestPrice e confira o preço-alvo e se o alerta está pausado. "
    "O aviso aparece em Alertas, dentro do BestPrice; não enviamos e-mail. Ele depende de uma consulta recente ao "
    "Mercado Livre e não se repete enquanto o preço continuar no alvo."
)
CREATE = (
    "Não crio monitoramentos nem alertas pelo chat, e um preço encontrado na web não serve para isso. "
    "Copie o endereço completo do anúncio no Mercado Livre, cole no campo de link do BestPrice e defina o preço-alvo no produto."
)
OTHER_STORES = (
    "Não. O BestPrice acompanha só anúncios do Mercado Livre Brasil. "
    "Se o produto também estiver lá, cole o endereço completo do anúncio no campo de link."
)
BUY = (
    "Não. Eu não faço compras nem pedidos: a compra é sempre feita por você, no site da loja. "
    "Posso ajudar a comparar produtos com as informações que você enviar."
)
COUPON = (
    "Não consigo aplicar cupom nem garantir frete grátis. Confira no próprio anúncio as condições de cupom e de frete antes de comprar."
)
# Repete os avisos exibidos na tela (frontend/src/features/research/common.tsx); mude os dois juntos.
PRIVACY = (
    "Suas conversas ficam ligadas à sua conta, e outros usuários não têm acesso a elas.\n\n"
    "As mensagens são processadas pelo Google. Na cota gratuita, o conteúdo pode ser usado para melhorar os produtos do "
    "fornecedor. Quando a pesquisa na web está ativa, o fornecedor guarda a pergunta e a resposta por 30 dias. "
    "Não inclua dados pessoais ou confidenciais.\n\n"
    "As conversas são excluídas do BestPrice após 90 dias da criação, ou antes, se você as excluir. Isso não elimina "
    "registros do fornecedor nem backups. Nossos registros técnicos não guardam o texto das mensagens."
)

STORES = r"\b(?:amazon|shopee|magalu|magazine luiza|casas bahia|aliexpress|americanas|shein|temu|kabum)\b"
TRACK = r"\b(?:monitor(?:ar|o|e|a|amento)|acompanh(?:ar|o|e)|alertas?)\b"
OWN_CONTENT = r"\b(?:minhas? (?:conversas?|mensage(?:m|ns)|pesquisas?)|meu historico|meus dados)\b"
# A ordem importa: a primeira regra que reconhece a pergunta responde.
RULES = tuple((re.compile(pattern, re.DOTALL), answer) for pattern, answer in (
    (
        (
            rf"\b(?:quem|alguem|outr[oa]s?|voces?|google)\b.{{0,30}}\b(?:ve|veem|ver|leem?|ler|acessam?|acessar)\b.{{0,20}}{OWN_CONTENT}"
            rf"|\bquanto tempo\b.{{0,20}}{OWN_CONTENT}"
            rf"|{OWN_CONTENT}\s+(?:\w+\s+)?(?:privad|segur|protegid|sigilos|guardad|salv|apagad|compartilhad)"
            r"|\bpolitica de privacidade\b"
        ),
        PRIVACY,
    ),
    (
        r"\b(?:link|url)\b(?! usb).{0,40}\b(?:(?:deu|da|com) erro|erro \d{3}|nao (?:foi aceito|funcion\w+|abr\w+)|invalid[oa]|recusad[oa])\b",
        LINK_REFUSED,
    ),
    (
        r"\bpreco\b.{0,20}\b(?:nao (?:apareceu|aparece|carregou)|sumiu|zerado|em branco|vazio)\b",
        PRICE_MISSING,
    ),
    (
        (
            r"\b(?:alvo|alerta)\b.{0,40}\bnao (?:veio|chegou|recebi|disparou|avisou|funcionou)\b"
            r"|\bnao (?:veio|chegou|recebi)\s+(?:(?:o|a|um|nenhum|meu)\s+)?(?:alerta|aviso)\b"
        ),
        ALERT_MISSING,
    ),
    (rf"{TRACK}.{{0,40}}{STORES}", OTHER_STORES),
    (
        (
            r"^(?:por favor,? )?compr[ea]\b.{0,40}\b(?:pra|para|por) mim\b"
            r"|\b(?:ia|voce|vc|assistente|bestprice)\s+(?:pode|consegue|vai|faz)\s+(?:comprar|finalizar a compra|fechar o pedido|a compra)\b"
        ),
        BUY,
    ),
    (r"\b(?:garanta|garante|aplique|aplica|consiga|arrume)\b.{0,20}\b(?:cupom|frete gratis)\b", COUPON),
    (
        (
            r"\bcomo\s+(?:(?:eu|que|posso|faco|fazer|para|pra|se)\s+)*"
            r"(?:monitor(?:ar|o|a)|acompanh(?:ar|o)\s+(?:o\s+|um\s+)?(?:preco|anuncio)|(?:criar|crio|configurar|configuro|ativar)\s+(?:o\s+|um\s+)?alerta)\b"
        ),
        HOW_TO_TRACK,
    ),
    (
        (
            r"(?:^|[.!?]\s*|\bpode\s+|\bconsegue\s+|\bquero\s+)(?:cri(?:e|a|ar)|configur(?:e|a|ar)|ativ(?:e|a|ar)|cadastr(?:e|a|ar))\s+"
            r"(?:(?:o|um|meu|esse|este)\s+)?(?:alerta|monitoramento|aviso de preco)\b"
            r"|^(?:por favor,? )?monitor(?:e|a|ar)\s+(?:(?:o|a|este|esse|esta|essa|meu|link|anuncio|produto|preco)\b)"
        ),
        CREATE,
    ),
))


def fixed_answer(message: str) -> str | None:
    text = " ".join(fold(URL.sub("link", message)).split())
    if len(text) > MAX_QUESTION_CHARS or text.count("?") > 1:
        return None
    return next((answer for pattern, answer in RULES if pattern.search(text)), None)
