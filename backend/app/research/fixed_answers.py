"""Perguntas sobre o BestPrice com resposta fixa: a IA não conhece as regras do produto."""

import re

from app.research.guardrails import URL, fold

# Mensagem maior ou com mais de uma pergunta vai para a IA, para nada ficar sem resposta.
MAX_QUESTION_CHARS = 120

NO_TRACKING = (
    "O BestPrice não monitora preços nem cria alertas, e eu também não faço isso pelo chat. Na página Ofertas, você "
    "encontra ofertas do Mercado Livre Brasil e vê o que se sabe sobre o preço de cada uma. Você pode salvar uma oferta "
    "nos favoritos para rever depois, mas o favorito não acompanha o preço nem avisa."
)
LINK_REFUSED = (
    "Se você queria acompanhar um preço pelo link, o BestPrice não oferece mais essa função. Se o link era de uma oferta, "
    "ela pode ter terminado: volte à página Ofertas e veja as que estão em vigor. Eu não abro links pelo chat, mas posso "
    "ajudar se você escrever o nome e as informações do produto."
)
PRICE_MISSING = (
    "Não. Preço ausente não é preço zero: quer dizer que o BestPrice não tem um valor válido para mostrar agora. "
    "Por aqui não consigo saber o motivo. Confira o valor no próprio anúncio do Mercado Livre."
)
ALERT_MISSING = (
    "O BestPrice não oferece mais alertas de preço, então não espere por esse aviso. Salvar uma oferta nos favoritos também "
    "não gera aviso. Para saber o preço atual, confira o anúncio no Mercado Livre. Para ver outras opções, abra a página Ofertas."
)
OTHER_STORES = (
    "Não. O BestPrice mostra só ofertas do Mercado Livre Brasil e não acompanha preços de nenhuma loja. "
    "Posso ajudar a comparar produtos com as informações que você enviar."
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
# "Alerta de queda" ou "de movimento" é recurso de um aparelho, não do BestPrice.
ALERT = r"\balertas?\b(?! d[eoa]s? (?!precos?\b|ofertas?\b|promoc|r\$|\d))"
FOLLOWED = r"(?:precos?|anuncios?|links?|produtos?|ofertas?|promoc\w+)\b"
FOLLOW = rf"(?:monitor(?:ar|o|a|am)\b(?:\W*$|\s+(?:\w+\s+){{0,2}}{FOLLOWED})|acompanh(?:ar|o|a|am)\s+(?:(?:o|os|um)\s+)?(?:precos?|anuncios?)\b)"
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
            rf"(?:\balvo\b|{ALERT}).{{0,40}}\b(?:nao|nunca) (?:veio|vieram|chegou|chegaram|recebi|disparou|avisou|funcionou)\b"
            rf"|\b(?:nao|nunca) (?:veio|chegou|recebi)\s+(?:(?:o|a|um|nenhum|meu)\s+)?(?:{ALERT}|aviso\b)"
            rf"|\bcade\s+(?:(?:o|os|meu|meus)\s+)*{ALERT}"
        ),
        ALERT_MISSING,
    ),
    (
        rf"{TRACK}.{{0,40}}{STORES}|\bbestprice\s+(?:so\s+)?(?:tem|mostra|busca|aceita|inclui|funciona|trabalha)\b.{{0,30}}{STORES}",
        OTHER_STORES,
    ),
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
            # Como fazer e se dá para fazer.
            rf"\b(?:como|da para|da pra|posso|consigo|quero|queria|pode|consegue|bestprice|voces?)\s+(?:(?:eu|que|posso|faco|fazer|para|pra|se)\s+)*{FOLLOW}"
            rf"|\bcomo\s+(?:(?:eu|que|posso|faco|fazer|para|pra|se)\s+)*(?:criar|crio|configurar|configuro|ativar|ativo)\s+(?:(?:o|um|meu)\s+)?{ALERT}"
            r"|\b(?:defin|configur|mud|alter|coloc)\w+\s+(?:(?:o|um|meu)\s+)?preco[- ]alvo\b"
            rf"|\bonde\b.{{0,20}}\bmeus?\s+(?:{ALERT}|monitoramentos?\b)"
            # Pedido para criar ou monitorar.
            r"|(?:^|[.!?]\s*|\bpode\s+|\bconsegue\s+|\bquero\s+)(?:cri(?:e|a|ar)|configur(?:e|a|ar)|ativ(?:e|a|ar)|cadastr(?:e|a|ar))\s+"
            rf"(?:(?:o|um|meu|esse|este)\s+)?(?:{ALERT}|(?:monitoramento|aviso de preco)\b)"
            r"|^(?:por favor,? )?monitor(?:e|a|ar)\s+"
            rf"(?:(?:este|esse|esta|essa|isso|meu)\b|(?:(?:o|a|os|as|um)\s+)?{FOLLOWED})"
            # Aviso de queda de preço.
            rf"|\breceb(?:er|o)\s+(?:(?:o|um|os|meus)\s+)?{ALERT}"
            r"|(?:\b(?:bestprice|voces?|favoritos?)\s+(?:me\s+)?|(?<!que )(?<!app )(?<!site )(?<!loja )\bme\s+)"
            r"avis(?:a|am|e|em|ar)\b.{0,30}\b(?:precos?|promoc\w+|ofertas?|baix\w+|cair|caiu)\b"
        ),
        NO_TRACKING,
    ),
))


def fixed_answer(message: str) -> str | None:
    text = " ".join(fold(URL.sub("link", message)).split())
    if len(text) > MAX_QUESTION_CHARS or text.count("?") > 1:
        return None
    return next((answer for pattern, answer in RULES if pattern.search(text)), None)
