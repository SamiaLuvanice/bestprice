# Plano 0089 — API de lista e detalhe de ofertas

[Spec](spec.md) · [Tarefas](tasks.md) · [#465](https://github.com/SamiaLuvanice/bestprice/issues/465)

## Contrato

Estende a "Consulta com sessão BestPrice" da
[0084](../0084-contrato-ofertas-lotes-sinteticos/plan.md). Autenticação pelo cookie de sessão.
Exemplos em [examples/v1](examples/v1): `list.json`, `detail.json` (A às 10h30) e `errors.json`.

### `GET /api/discovery/v1/offers`

| Parâmetro | Regra |
| --- | --- |
| `q` | Trecho do título, 1 a 200 caracteres depois de remover espaços das pontas |
| `category` | Igualdade exata, 1 a 80 caracteres |
| `min_price`, `max_price` | Texto decimal da 0084 (`"80.00"`), inclusivos |
| `sort` | `recent` (padrão), `price_asc`, `price_desc`, `opportunity` |
| `limit` | 1 a 50, padrão 20. Pode mudar entre páginas |
| `cursor` | Opaco, devolvido intacto com a mesma ordem e filtros |

200: `version`, `source`, `items`, `next_cursor` (nulo na última) e `empty_reason` (`empty`,
`no_match` ou nulo; sempre nulo em página pedida com cursor).

### `GET /api/discovery/v1/offers/{id}`

200: o objeto da lista mais `price_history`, com até 100 preços mais recentes, do mais antigo ao
mais novo (`observed_at`, `price`). Nulo sempre que `assessment.coverage` for nulo.

### Objeto da oferta

Campos da 0084 mais `assessment`, com os nomes da 0088: `reasons`, `explanation`, `previous_low`,
`absolute_change`, `percentage_change`, `low_difference`, `changed_at`, `coverage`
(`starts_at`, `ends_at`) e `source_discount` (`reference_price`, `amount`, `percentage`).
`id` é o UUID da identidade, aceito só na forma canônica em minúsculas. Dinheiro e percentual são texto decimal; instantes, UTC com `Z`.

### Erros

Corpo plano `{code, field, message}` da 0084, na ordem de verificação:

| HTTP | Código | Quando |
| --- | --- | --- |
| 401 | `unauthenticated` | Sem sessão válida, antes de qualquer outra verificação |
| 503 | `disabled` | Descoberta desligada ou nenhuma fonte liberada no ambiente |
| 422 | `invalid_field`, `invalid_range`, `invalid_cursor` | Parâmetros |
| 404 / 410 | `not_found` / `expired` | Detalhe |
| 503 | `source_unavailable` | Banco indisponível, ou sem ofertas em vigor e última coleta falhada |

Respostas com `Cache-Control: private, no-store`.

## Arquivos

- `backend/app/discovery/offer_routes.py`: rotas, sessão, tradução de erros.
- `backend/app/discovery/offer_schemas.py`: parâmetros e respostas.
- `backend/app/discovery/offer_cursor.py`: codificar e validar o cursor.
- `backend/app/discovery/offer_queries.py`: SQL da página, das ordens e dos estados vazios.
- `backend/app/discovery/offer_service.py`: junta página, avaliação e resposta.
- `errors.py`, `settings.py`, `main.py`: erros novos, fonte visível, registro da rota.
- `frontend/src/features/discovery/api.ts`: cliente tipado, ainda sem tela.

## Decisões

1. **Oportunidades são ordenadas no banco.** Ordenar em Python exigiria carregar todas as ofertas a
   cada página. Duplica em SQL a conta de anterior, mínimo e percentual da 0088, então um teste
   compara as duas implementações com séries aleatórias. Os números da resposta continuam vindo só
   da 0088. Descartado: colunas calculadas na ingestão (migração e risco de divergir da série).
2. **Paginação por chave, sem `OFFSET`**, sempre desempatada pelo `id`.
3. **O cursor carrega a última chave, a ordem e um resumo dos filtros, sem assinatura.** Adulterar
   só muda a posição de leitura de dados que a pessoa já pode ver; cada valor é validado.
4. **Erro plano da 0084**, inclusive no 401, que nas demais rotas usa outro envelope. Uma classe de
   rota traduz tudo num só lugar.
5. **Sem migração.** Medir antes de criar índice; ver verification.md.
6. **A fonte visível vem do ambiente**, nunca da consulta, e entra em toda leitura.

## Riscos

- A avaliação lê a série inteira de cada oferta da página. É proporcional ao histórico guardado, não
  ao número de consultas. Rever na #469, com a cadência da fonte real.
- A busca por trecho percorre as ofertas em vigor. Aceitável no volume atual.
- O cliente da SPA não é usado por nenhuma tela até a #466.
