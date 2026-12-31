"""Perguntas sobre o BestPrice com resposta fixa: a IA não conhece as regras do produto."""

import re

from app.research.guardrails import BODY, SERVICE_NAME, URL, fold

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
# "Alerta de queda" ou "sonoro" é recurso de um aparelho, não do BestPrice.
ANY_ALERT = r"\balertas?\b(?! (?:sonor|vibrat|luminos|visua))(?! d[eoa]s? (?!precos?\b|ofertas?\b|promoc|r\$|\d))"
ALERT = rf"{ANY_ALERT}(?! n[oa]s? (?!bestprice|chat))"
NOTICE = r"\bavisos?\b(?! d[eoa]s? (?!precos?\b|ofertas?\b|promoc))"
TRACK = rf"(?:\bmonitor(?:ar|o|e|a|am|amento)\b|\bacompanh(?:ar|o|e|a|am) (?:(?:o|os|um) )?(?:precos?|anuncios?)\b|{ANY_ALERT})"
FOLLOWED = r"(?:precos?|anuncios?|links?|produtos?(?! quimic)|ofertas?|promoc\w+)\b"
FOLLOW = (
    rf"(?:monitor(?:ar|o|a|am)\b(?:\W*$|\s+(?:\w+\s+){{0,2}}{FOLLOWED})"
    r"|acompanh(?:ar|o|a|am)\s+(?:(?:o|os|um)\s+)?(?:precos?|anuncios?)\b)"
)
ASK = r"\b(?:como|da para|da pra|tem como|e possivel|posso|consigo|quero|queria|pode|consegue)\s+(?:(?:eu|que|posso|faco|fazer|para|pra|se)\s+)*"
CREATE = r"(?:cri(?:e|a|ar|o)|configur(?:e|a|ar|o)|ativ(?:e|a|ar|o)|cadastr(?:e|a|ar|o))\s+(?:(?:o|um|meu|esse|este)\s+)?"
PRICE_ALERT = r"alertas? de (?:precos?|promoc\w+|ofertas?)\b"
PRICE_EVENT = (
    r"(?:(?:quando|se|caso|assim que)\s+(?:(?:o|os|esse|este)\s+)?(?:"
    r"precos?\b.{0,20}\b(?:cai|cair|caem|baixa|baixar|mudar|diminuir|reduzir)\b"
    r"|(?:baixa|baixar)\W*$|(?:cai|cair|baixa|baixar) (?:o|de) preco\b"
    r"|(?:tem|tiver|houver|aparecer|surgir)\b.{0,15}\b(?:ofertas?|promoc\w+)|(?:ficar|estiver) mais barato)"
    r"|(?:de|sobre) (?:promoc\w+|ofertas?|(?:queda|mudanca)s? de precos?)\b)"
)
OWN_CONTENT = r"\b(?:minhas? (?:conversas?|mensage(?:m|ns)|pesquisas?)|meu historico|meus dados)\b"
# Pergunta sobre outro serviço: a resposta sobre o BestPrice não serve.
OTHER_SERVICE = re.compile(
    rf"\b{SERVICE_NAME}\b|\b(?:mercado livre|a loja) (?:me )?avisa\b"
    r"|\b(?:qual|quais|que|algum|alguma|existe|outro|outra|um|uma)\s+(?:apps?|aplicativos?|sites?|lojas?|servicos?|extensao)\b"
)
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
        (
            r"(?<!tp-)(?<!tp )(?<!d-)\b(?:links?|urls?)\b(?! usb).{0,40}"
            r"\b(?:(?:deu|da|com) erro|erro \d{3}|nao (?:foi aceito|foram aceitos|funcion\w+|abr\w+)|invalid[oa]s?|recusad[oa]s?)\b"
            r"|\b(?:nao aceit\w+|recus\w+)\s+(?:(?:o|os|meu|meus|esse|este)\s+)?(?:links?|urls?)\b"
            r"|\bonde\b.{0,15}\b(?:colo|colar|coloco|colocar)\b.{0,10}\b(?:link|url)\b"
        ),
        LINK_REFUSED,
    ),
    (
        r"\bpreco\b.{0,20}\b(?:nao (?:apareceu|aparece|carregou)|sumiu|zerado|em branco|vazio)\b",
        PRICE_MISSING,
    ),
    (
        (
            rf"(?:\balvo\b(?! de (?!r\$|\d|precos?\b))|{ALERT}|{NOTICE}).{{0,40}}"
            r"\b(?:nao|nunca) (?:veio|vieram|chegou|chegaram|recebi|disparou|avisou|funcionou)\b"
            rf"|\b(?:nao|nunca) (?:veio|chegou|recebi)\s+(?:(?:o|a|um|nenhum|meu)\s+)?(?:{ALERT}|{NOTICE})"
            rf"|\bcade\s+(?:(?:o|os|meu|meus)\s+)*{ALERT}"
        ),
        ALERT_MISSING,
    ),
    (
        (
            rf"{TRACK}.{{0,40}}{STORES}|\bbestprice\s+(?:so\s+)?(?:tem|mostra|busca|aceita|inclui|funciona|trabalha)\s+"
            rf"(?:(?:ofertas?|produtos?|anuncios?|links?|itens)\s+)?(?:(?:com|para)\s+)?(?:(?:a|o|d[ao]|n[ao])\s+)?{STORES}"
        ),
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
            # Como fazer, se dá para fazer e se o produto faz.
            rf"{ASK}(?:{FOLLOW}|{CREATE}(?:{ALERT}|(?:monitoramento|aviso de preco)\b))|\b(?:bestprice|voces?|favoritos?)\s+{FOLLOW}"
            r"|\b(?:bestprice|voces?)\s+(?:tem|possui|oferecem?|criam?|enviam?|mandam?|fazem?)\s+"
            rf"(?:(?:um|algum)\s+)?(?:{ALERT}|monitoramento\b)"
            rf"|\b(?:quero|queria|preciso de|como funcionam?)\s+(?:(?:o|os|um)\s+)?{PRICE_ALERT}"
            r"|\b(?:como|onde|posso)\b.{0,15}\b(?:defin|configur|mud|alter|coloc)\w+\s+(?:(?:o|um|meu)\s+)?preco[- ]alvo\b"
            rf"|\bonde\b.{{0,20}}\bmeus?\s+(?:{ALERT}|monitoramentos?\b)"
            # Pedido para criar, monitorar ou avisar.
            rf"|(?:^|[.!?]\s*|\bpode\s+){CREATE}(?:{ALERT}|(?:monitoramento|aviso de preco)\b)"
            r"|^(?:por favor,? )?(?:acompanh(?:e|a|ar)\s+(?:(?:o|os)\s+)?precos?\b"
            rf"|monitor(?:e|a|ar)\s+(?!(?:\w+\s+)?{BODY})(?:(?:o|a|os|as|este|esse|esta|essa|isso|meu)\b|{FOLLOWED}))"
            rf"|\breceb(?:er|o)\s+(?:(?:o|um|os|meus)\s+)?{ALERT}"
            rf"|\b(?:avis(?:a|am|e|em|ar)|notifi(?:ca|cam|que|car))\b.{{0,20}}\b{PRICE_EVENT}"
        ),
        NO_TRACKING,
    ),
))


def fixed_answer(message: str) -> str | None:
    text = " ".join(fold(URL.sub("link", message)).split())
    if len(text) > MAX_QUESTION_CHARS or text.count("?") > 1:
        return None
    answer = next((answer for pattern, answer in RULES if pattern.search(text)), None)
    if answer in (NO_TRACKING, ALERT_MISSING) and "bestprice" not in text and (OTHER_SERVICE.search(text) or re.search(STORES, text)):
        return None
    return answer
