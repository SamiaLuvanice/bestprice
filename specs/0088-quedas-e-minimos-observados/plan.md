# Plano 0088 — quedas e mínimos observados

[Spec](spec.md) · [Tarefas](tasks.md) · [#464](https://github.com/SamiaLuvanice/bestprice/issues/464)

## Contrato

Nenhuma rota nova ou alterada. O resultado é um objeto interno que a #465 vai serializar.
`comparable_price` e `previous_price` têm o sentido e a nulidade da
[0084](../0084-contrato-ofertas-lotes-sinteticos/plan.md).

| Campo de `Assessment` | Conteúdo |
| --- | --- |
| `offer_id` | Identificador da oferta |
| `reasons` | Tupla de códigos, em ordem fixa |
| `explanation` | Texto curto em português, sem datas (o fuso é da interface) |
| `comparable_price`, `previous_price`, `previous_low` | `Decimal` ou nulo |
| `absolute_change`, `percentage_change` | Atual menos anterior, com sinal, como no card do acompanhamento |
| `low_difference` | Atual menos mínimo anterior, com sinal |
| `changed_at` | Instante da última mudança, nulo sem anterior |
| `coverage` | `starts_at` e `ends_at`, nulo sem comparação histórica |
| `source_discount` | `reference_price`, `amount`, `percentage`, nulo se não houver |

| Motivo | Quando |
| --- | --- |
| `expired`, `conditional`, `ambiguous_context` | Não comparável. O primeiro aplicável, nesta ordem |
| `history_not_allowed` | Fonte sem direito a histórico |
| `incomplete_history` | A série não termina no preço atual ou tem valor não positivo |
| `no_previous_price` | Não há valor diferente anterior |
| `price_drop`, `price_increase` | Variação |
| `new_low`, `equals_low`, `above_low` | Posição diante do mínimo anterior |
| `source_discount` | A fonte anuncia referência maior que o preço |

## Arquivos

- `backend/app/discovery/assessment.py` (novo): regras puras `assess` e `rank_opportunities`,
  textos e política de histórico por fonte. Sem banco nem relógio global.
- `backend/app/discovery/repository.py`: `load_series`, uma consulta para todas as ofertas.
- `backend/app/discovery/service.py`: `assess_offers`, que só carrega a série das fontes
  autorizadas.
- Testes: `test_discovery_assessment.py` (puro) e
  `test_discovery_assessment_integration.py` (PostgreSQL).

## Decisões

1. **Calcular na leitura, sem gravar indicadores.** São poucas linhas por oferta.
   Descartado: colunas calculadas na ingestão, que exigiriam migração e poderiam divergir da
   série. Reabrir se a #465 precisar ordenar por queda no banco.
2. **A série é limitada pelo `last_observed_at` da oferta lida.** Um lote confirmado entre a
   leitura da oferta e a da série não pode comparar o preço antigo com o novo.
3. **Série inconsistente não gera número.** Se ela não termina no preço atual, a resposta é
   `incomplete_history` em vez de um palpite.
4. **Política de fonte por lista de permissão no código.** Só `synthetic` consta. Mudar direitos
   de uma fonte é decisão revisada em PR, não variável de ambiente.
5. **Percentual publicado ordena.** Usar o valor exato faria duas ofertas com o mesmo "20,00%"
   aparecerem numa ordem que a pessoa não consegue explicar.

## Riscos

- Nada consome o cálculo até a #465. Os testes de integração são a única prova de uso.
- Aviso posterior de indisponibilidade não chega à oferta guardada (0086); ver spec. Pendência para a #469.
- A cobertura não mede lacunas (ver spec). O texto evita sugerir continuidade.
