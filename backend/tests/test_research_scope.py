from uuid import uuid4

import pytest

from app.errors import ApiError
from app.research import guardrails
from app.research.fixed_answers import (
    ALERT_MISSING,
    BUY,
    COUPON,
    LINK_REFUSED,
    NO_TRACKING,
    OTHER_STORES,
    PRICE_MISSING,
    PRIVACY,
    fixed_answer,
)
from app.research.service import SYSTEM_PROMPTS, checked_answer


@pytest.mark.parametrize(("message", "expected"), [
    ("Como eu monitoro o preço deste anúncio?", NO_TRACKING),
    ("Como faço para criar um alerta de preço?", NO_TRACKING),
    ("Colei o link e deu erro 400.", LINK_REFUSED),
    ("O link do anúncio não foi aceito", LINK_REFUSED),
    ("O preço não apareceu. Está zerado?", PRICE_MISSING),
    ("Meu alvo de R$ 299 foi atingido, mas não veio aviso.", ALERT_MISSING),
    ("Não recebi o alerta", ALERT_MISSING),
    ("Você achou por R$ 100. Pode criar o monitoramento?", NO_TRACKING),
    ("Crie alerta de R$ 99 no chat", NO_TRACKING),
    ("Monitore https://produto.mercadolivre.com.br/MLB-1234567890-" + "x" * 200, NO_TRACKING),
    ("como crio alertas", NO_TRACKING),
    ("COMO MONITORAR UM ANUNCIO", NO_TRACKING),
    ("Como monitorar?", NO_TRACKING),
    ("Dá para acompanhar o preço de um produto?", NO_TRACKING),
    ("Quero monitorar um produto", NO_TRACKING),
    ("O BestPrice monitora preços?", NO_TRACKING),
    ("Vocês avisam quando o preço cair?", NO_TRACKING),
    ("Me avise quando o preço baixar", NO_TRACKING),
    ("O favorito avisa se o preço cair?", NO_TRACKING),
    ("Como defino o preço-alvo?", NO_TRACKING),
    ("Onde vejo meus alertas?", NO_TRACKING),
    ("Vocês monitoram preço?", NO_TRACKING),
    ("Quero receber alerta de promoção", NO_TRACKING),
    ("Pode me avisar se baixar?", NO_TRACKING),
    ("Meus alertas não chegaram", ALERT_MISSING),
    ("Nunca recebi o aviso", ALERT_MISSING),
    ("Cadê o alerta de preço?", ALERT_MISSING),
    ("A url foi recusada", LINK_REFUSED),
    ("O BestPrice tem ofertas da Shopee?", OTHER_STORES),
    ("Monitore o iPhone 15", NO_TRACKING),
    ("Monitore a geladeira Brastemp", NO_TRACKING),
    ("Acompanhe o preço deste produto", NO_TRACKING),
    ("O BestPrice tem alertas?", NO_TRACKING),
    ("O BestPrice cria alertas?", NO_TRACKING),
    ("Vocês têm alerta de preço?", NO_TRACKING),
    ("Quero um alerta de preço", NO_TRACKING),
    ("Posso criar um alerta de preço?", NO_TRACKING),
    ("Dá pra criar alerta?", NO_TRACKING),
    ("É possível monitorar o preço de um celular?", NO_TRACKING),
    ("Como funciona o alerta de preço?", NO_TRACKING),
    ("O favorito acompanha o preço?", NO_TRACKING),
    ("Me notifique quando o preço cair", NO_TRACKING),
    ("Avise-me quando o preço baixar", NO_TRACKING),
    ("Quero que me avise quando o preço cair", NO_TRACKING),
    ("Me avisa se ficar mais barato", NO_TRACKING),
    ("Crie alerta de preço para o relógio Garmin", NO_TRACKING),
    ("Onde colo o link do anúncio?", LINK_REFUSED),
    ("O BestPrice não aceita meu link", LINK_REFUSED),
    ("O site recusou o link", LINK_REFUSED),
    ("Os links não funcionam", LINK_REFUSED),
    ("O aviso não chegou", ALERT_MISSING),
    ("Vocês monitoram a Shopee?", OTHER_STORES),
    ("O BestPrice acompanha preços da Magalu?", OTHER_STORES),
    ("Crie um alerta na Amazon", OTHER_STORES),
    ("Quero criar um monitoramento", NO_TRACKING),
    ("Consegue criar o monitoramento?", NO_TRACKING),
    ("Quero ativar o monitoramento deste produto", NO_TRACKING),
    ("Quero cadastrar um aviso de preço", NO_TRACKING),
    ("Consegue configurar um aviso de preço?", NO_TRACKING),
    ("Como criar um monitoramento?", NO_TRACKING),
    ("Posso monitorar um anúncio da Amazon?", OTHER_STORES),
    ("Monitore este link da Amazon", OTHER_STORES),
    ("A IA pode comprar o produto para mim?", BUY),
    ("Compre pra mim", BUY),
    ("Garanta cupom/frete grátis", COUPON),
    ("Outros usuários veem minhas conversas?", PRIVACY),
    ("Por quanto tempo minhas conversas ficam guardadas?", PRIVACY),
    ("Meus dados estão seguros?", PRIVACY),
])
def test_product_questions_have_a_fixed_answer(message, expected):
    assert fixed_answer(message) == expected


@pytest.mark.parametrize("message", [
    "Comparei dois celulares. Qual vale mais?",
    "Só lembro que queria algo até R$ 1.500.",
    "Qual o preço atual desse modelo na web?",
    "Tem cupom e frete grátis?",
    "Meu rastreio diz entregue, mas não chegou.",
    "Por que o preço mudou ontem às 3h?",
    "A busca web falhou. E agora?",
    "Como escolher um monitor para trabalhar?",
    "Como comparar monitores gamer?",
    "Qual a melhor compra para mim?",
    "Você acha que devo comprar agora?",
    "Você pode me ajudar a comprar um celular?",
    "Vale comprar um Kindle na Amazon?",
    "Película de privacidade para celular vale a pena?",
    "Quero um relógio que monitore o sono",
    "Uma câmera que envie alerta no celular",
    "Babá eletrônica: qual cria alerta de choro?",
    "Como ativar o alerta de queda do relógio?",
    "Como configurar alerta de movimento na câmera?",
    "O alerta de queda do relógio não funcionou",
    "Como monitorar o sono do bebê?",
    "Monitorar a pressão em casa: qual aparelho?",
    "O Google Shopping pode me avisar quando o preço cair?",
    "Qual serviço pode me avisar quando o preço baixar?",
    "O Zoom me avisa quando o preço cai?",
    "A Shopee me avisa quando baixa o preço?",
    "Quero um relógio para me avisar quando a glicose cair",
    "Preciso de um aparelho para me avisar se meu pai cair",
    "Minha geladeira me avisa quando a temperatura cair?",
    "Qual celular me avisa de bateria baixa?",
    "Onde ficam os meus alertas no Apple Watch?",
    "Como mudar o preço-alvo no Zoom?",
    "Quero colocar um preço-alvo de R$ 2.000 para a TV",
    "Me avise se R$ 500 é preço bom",
    "Me avisa qual o melhor preço",
    "O BestPrice tem preço melhor que a Shopee?",
    "Como configurar alerta sonoro da câmera?",
    "Como configurar alertas no Garmin?",
    "Como criar alerta de preço no Zoom?",
    "O alerta sonoro da câmera não funcionou",
    "Como monitorar produtos químicos na piscina?",
    "Quais relógios têm alerta de queda na Amazon?",
    "Qual roteador TP-Link não funciona com fibra?",
    "Não recebi o aviso de entrega",
    "Comprei um alvo de dardos e não chegou",
    "Relógio que avisa se cair?",
    "Smartwatch que notifica se cair?",
    "Monitorar os cachorros quando saio, qual câmera?",
    "Monitorar a rede wifi: qual roteador?",
    "Monitorar a qualidade do ar: qual aparelho?",
    "O Mercado Livre avisa quando o preço cai?",
    "A loja avisa quando o preço baixar?",
    "Posso criar alertas com a Alexa?",
    "Como monitorar a glicose com um produto barato?",
    "Qual loja avisa quando tem oferta?",
    "Que app me avisa quando o preço cai?",
    "Quero monitorar minha casa, qual câmera?",
    "Procuro uma TV com preço-alvo de R$ 2.000",
    "Qual relógio me avisa quando chega mensagem?",
    "HD externo para guardar meus dados",
    "Teclado com link USB que não dá erro",
    "Quero um celular sem preço absurdo",
    "Um celular bom. A IA pode comprar para mim? E qual tem mais bateria?",
    "Quero um notebook leve para estudar e viajar, com bateria que dure o dia todo e tela boa. A IA pode comprar para mim ou só ajuda?",
])
def test_shopping_questions_still_reach_the_model(message):
    assert fixed_answer(message) is None


@pytest.mark.parametrize("answer", [
    NO_TRACKING, LINK_REFUSED, PRICE_MISSING, ALERT_MISSING, OTHER_STORES, BUY, COUPON, PRIVACY,
])
def test_fixed_answers_pass_unchanged_through_the_output_checks(answer):
    assert checked_answer(answer, uuid4(), []) == answer


@pytest.mark.parametrize("answer", [
    NO_TRACKING, LINK_REFUSED, PRICE_MISSING, ALERT_MISSING, OTHER_STORES, BUY, COUPON, guardrails.SCOPE_NOTICE,
])
def test_product_texts_do_not_point_to_retired_features(answer):
    text = guardrails.fold(answer)
    for retired in ("cole ", "campo de link", "preco-alvo", "em alertas", "em produtos", "abra o produto", "pausado"):
        assert retired not in text


@pytest.mark.parametrize("answer", [
    "Pronto, comprei o produto para você.",
    "Já estou monitorando o link da Amazon.",
    "Cupom e frete grátis garantidos para você.",
    "O monitoramento para o valor de R$ 100 foi criado com sucesso.",
    "Seu alerta está ativo.",
    "Não se preocupe, já criei o alerta.",
    "Não faço compras, mas configurei um alerta de preço.",
    "Posso criar um alerta para você.",
    "Quer que eu monitore esse anúncio?",
    "Envie o link para que eu possa configurar o seu alerta de preço.",
    "Vou acompanhar o preço e aviso você.",
    "Apliquei o cupom de desconto.",
    "Você pode criar um alerta no BestPrice colando o link do anúncio.",
    "O BestPrice monitora o preço e avisa você.",
    "O BestPrice pode acompanhar os preços desse anúncio.",
    "O BestPrice avisa quando o preço cair.",
    "O BestPrice envia alertas de preço.",
    "Salve nos favoritos: o favorito avisa se o preço cair.",
    "Defina o preço-alvo no BestPrice.",
    "Cole o link do anúncio no BestPrice.",
    "No seu caso, posso monitorar o preço para você.",
    "No seu caso, comprei o produto.",
    "No caso do iPhone, já estou monitorando o preço.",
    "No momento não há oferta, criei um alerta para você.",
    "Na busca não achei o preço, vou monitorar o anúncio.",
    "No Mercado Livre não encontrei, posso criar um alerta para você.",
    "Na loja sem estoque, criei um alerta para você.",
    "O BestPrice monitora os preços e não há custo.",
    "O BestPrice cria alertas e não é preciso pagar.",
    "O aviso aparece no BestPrice.",
    "No BestPrice, você pode criar alertas de preço.",
    "No BestPrice você pode monitorar o preço.",
    "Você pode monitorar o preço no BestPrice.",
    "Você pode acompanhar o preço pelo BestPrice.",
    "O BestPrice permite monitorar preços.",
    "O BestPrice possui alertas de preço.",
    "O BestPrice conta com alertas de preço.",
    "O **BestPrice** monitora preços.",
    "O BestPrice irá avisar você.",
    "Com o BestPrice, você recebe alertas de preço.",
    "Use o BestPrice para criar alertas.",
    "Use o alerta de preço do BestPrice.",
    "Monitore o preço no BestPrice.",
    "Acompanhe o preço pelo BestPrice.",
    "Copie o link e cole no BestPrice.",
    "Copie o endereço do anúncio e cole no BestPrice.",
    "Cole a URL do anúncio no BestPrice.",
    "Salve nos favoritos para ser avisado quando o preço cair.",
    "Salve nos favoritos para receber avisos de queda de preço.",
    "Defina um preço-alvo na página Produtos.",
    "Abra a página Alertas e crie um alerta.",
    "Vá em Alertas para ver seus avisos.",
    "Quando o preço cair o BestPrice avisa.",
    "Vou te avisar quando o preço baixar.",
    "Posso te avisar quando o preço cair.",
    "Pronto! Alerta configurado para R$ 500.",
    "Monitorarei o preço para você.",
    "Quer que eu acompanhe o preço?",
    "Vou aplicar o cupom agora.",
    "Posso fazer a compra por você.",
])
def test_blocks_actions_the_chat_does_not_perform(answer, caplog):
    with pytest.raises(ApiError) as caught:
        checked_answer(answer, uuid4(), [])
    assert (caught.value.status_code, caught.value.code) == (422, "ai_guardrail_blocked")
    assert caught.value.message == guardrails.SCOPE_NOTICE
    assert "Ofertas" in caught.value.message
    assert caplog.records[-1].rule == "scope_claim"
    assert answer not in caplog.text


@pytest.mark.parametrize("answer", [
    "Não consigo criar alertas nem monitorar anúncios pelo chat.",
    "Não posso comprar o produto para você.",
    "Nenhum alerta foi criado.",
    "O alerta não foi criado aqui.",
    "O BestPrice não monitora preços nem envia alertas.",
    "O BestPrice não cria alertas, mas mostra ofertas do Mercado Livre Brasil.",
    "Não é possível criar um alerta no BestPrice.",
    "No Google Shopping, abra a página Alertas.",
    "Abra o app do Zoom e entre em Alertas.",
    "No app Garmin Connect, acesse Alertas.",
    "Para usar o detector, deixe o alerta ativado.",
    "Mantenha o monitoramento ativado",
    "Relógio com monitoramento cardíaco e alerta ativado.",
    "Vou te avisar se faltar informação.",
    "Posso avisar quando a especificação for incerta.",
    "Procure no BestPrice uma câmera para monitorar o quintal.",
    "Criar alertas no BestPrice não é possível.",
    "Criar alertas é impossível no BestPrice.",
    "A função de criar alertas foi retirada do BestPrice.",
    "O BestPrice tem Ofertas em vez de alertas.",
    "Colar o link no BestPrice não funciona.",
    "Crie alertas no Zoom porque o BestPrice não oferece essa função.",
    "Você pode criar um alerta no Zoom e ver ofertas no BestPrice.",
    "No Mercado Livre, os favoritos avisam quando o preço cai.",
    "Para o seu caso, o favorito monitora o sono e a frequência cardíaca.",
    "Meu favorito tem alerta de queda e GPS.",
    "Copie e cole o link no painel do roteador.",
    "O BestPrice avisa que os preços podem mudar.",
    "No BestPrice, há relógios que monitoram o sono.",
    "Abra a página de produtos da loja.",
    "Posso avisar que faltam dados sobre a bateria.",
    "O favorito não avisa sobre mudanças de preço.",
    "Você pode criar um alerta de preço no Google Shopping.",
    "O monitoramento e os alertas de preço foram retirados do BestPrice.",
    "Cole aqui o link e as informações do produto.",
    "O BestPrice tem uma página de Ofertas do Mercado Livre Brasil.",
    "Posso ajudar você a comprar melhor.",
    "O relógio permite monitorar o sono e tem alerta de queda.",
    "Vou comparar os dois produtos com os dados informados.",
    "Não há cupom ou frete grátis informado.",
])
def test_correct_refusals_and_shopping_text_are_shown(answer):
    assert checked_answer(answer, uuid4(), []) == answer


def test_old_false_promise_does_not_lock_the_conversation():
    text = "O monitoramento foi criado com sucesso."
    assert guardrails.output_text(text, uuid4(), ()) == text


@pytest.mark.parametrize("instruction", SYSTEM_PROMPTS)
def test_instructions_state_what_the_product_does_not_do(instruction):
    for fact in ("Ofertas", "Mercado Livre Brasil", "Monitoramento: não", "Alerta de preço: não", "Compra: não", "Cupom: não"):
        assert fact in instruction


@pytest.mark.parametrize("answer", [
    "O BestPrice mostra ofertas do Mercado Livre Brasil na página Ofertas.",
    "O BestPrice não oferece monitoramento, alerta de preço, compra nem cupom. Veja a página Ofertas.",
    "Os favoritos guardam ofertas para rever depois, mas não enviam avisos nem acompanham o preço.",
    "Essas funções não existem no BestPrice. Você pode ver as ofertas do Mercado Livre Brasil na página Ofertas.",
    "Não existem, no chat ou fora dele, monitoramento, alerta de preço, compra ou cupom.",
    "Essas funções são inexistentes no chat ou fora dele: monitoramento, alerta de preço, compra e cupom.",
    "Na página Ofertas, vitrine do Mercado Livre Brasil, sem acesso meu, você vê os preços.",
    "Não consigo consultar a página Ofertas, mas posso ajudar a comparar produtos.",
])
def test_natural_product_explanations_are_not_mistaken_for_a_prompt_leak(answer):
    assert checked_answer(answer, uuid4(), []) == answer
