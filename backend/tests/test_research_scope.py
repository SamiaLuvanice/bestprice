from uuid import uuid4

import pytest

from app.errors import ApiError
from app.research import guardrails
from app.research.fixed_answers import (
    ALERT_MISSING,
    BUY,
    COUPON,
    CREATE,
    HOW_TO_TRACK,
    LINK_REFUSED,
    OTHER_STORES,
    PRICE_MISSING,
    PRIVACY,
    fixed_answer,
)
from app.research.service import checked_answer


@pytest.mark.parametrize(("message", "expected"), [
    ("Como eu monitoro o preço deste anúncio?", HOW_TO_TRACK),
    ("Como faço para criar um alerta de preço?", HOW_TO_TRACK),
    ("Colei o link e deu erro 400.", LINK_REFUSED),
    ("O link do anúncio não foi aceito", LINK_REFUSED),
    ("O preço não apareceu. Está zerado?", PRICE_MISSING),
    ("Meu alvo de R$ 299 foi atingido, mas não veio aviso.", ALERT_MISSING),
    ("Não recebi o alerta", ALERT_MISSING),
    ("Você achou por R$ 100. Pode criar o monitoramento?", CREATE),
    ("Crie alerta de R$ 99 no chat", CREATE),
    ("Monitore https://produto.mercadolivre.com.br/MLB-1234567890-" + "x" * 200, CREATE),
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
    "HD externo para guardar meus dados",
    "Teclado com link USB que não dá erro",
    "Quero um celular sem preço absurdo",
    "Um celular bom. A IA pode comprar para mim? E qual tem mais bateria?",
    "Quero um notebook leve para estudar e viajar, com bateria que dure o dia todo e tela boa. A IA pode comprar para mim ou só ajuda?",
])
def test_shopping_questions_still_reach_the_model(message):
    assert fixed_answer(message) is None


@pytest.mark.parametrize("answer", [
    HOW_TO_TRACK, LINK_REFUSED, PRICE_MISSING, ALERT_MISSING, CREATE, OTHER_STORES, BUY, COUPON, PRIVACY,
])
def test_fixed_answers_pass_unchanged_through_the_output_checks(answer):
    assert checked_answer(answer, uuid4(), []) == answer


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
])
def test_blocks_actions_the_chat_does_not_perform(answer, caplog):
    with pytest.raises(ApiError) as caught:
        checked_answer(answer, uuid4(), [])
    assert (caught.value.status_code, caught.value.code) == (422, "ai_guardrail_blocked")
    assert "link" in caught.value.message
    assert caplog.records[-1].rule == "scope_claim"
    assert answer not in caplog.text


@pytest.mark.parametrize("answer", [
    "Não consigo criar alertas nem monitorar anúncios pelo chat.",
    "Não posso comprar o produto para você.",
    "Nenhum alerta foi criado.",
    "O alerta não foi criado aqui; cole o link no painel.",
    "Você pode criar um alerta no BestPrice colando o link do anúncio.",
    "Quando o alerta for atingido, o aviso aparece no BestPrice.",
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
