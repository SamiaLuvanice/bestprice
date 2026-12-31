# Verificação 0100

**31/12/2026.** Implementação da [#533](https://github.com/SamiaLuvanice/bestprice/issues/533); aguarda revisão independente e aprovação dos textos.

## Critérios

| Critério | Evidência em `backend/tests/test_research_scope.py` |
|---|---|
| AC01, AC02 | `test_product_questions_have_a_fixed_answer` e `test_product_texts_do_not_point_to_retired_features` |
| AC03, AC04 | `test_blocks_actions_the_chat_does_not_perform`: promessas da 0095 e nove frases novas sobre o BestPrice e o favorito |
| AC05 | `test_product_texts_do_not_point_to_retired_features`; o texto de preço ausente já não citava monitoramento e foi mantido |
| AC06 | `test_shopping_questions_still_reach_the_model` e `test_correct_refusals_and_shopping_text_are_shown` |
| AC07 | `test_instructions_state_what_the_product_does_not_do` e `test_natural_product_explanations_are_not_mistaken_for_a_prompt_leak` |
| AC08 | Textos de privacidade, compra e cupom sem alteração; suítes `test_research_*` verdes, inclusive a de conversa antiga e as rotas JSON e SSE |
| AC09 | Leitura de `AssistantPage.tsx`, `common.tsx`, `ResearchArea.tsx` e `state.ts`: os avisos tratam de processamento, retenção e dados não verificados. Nenhuma mudança necessária |

## Comandos

- **Red:** 49 falhas e 74 aprovados antes do código, pelas respostas antigas e regras ausentes. Uma segunda rodada, com casos achados em sondagem manual, teve 6 falhas. **Green:** 131 aprovados.
- **Suíte do backend**, em três partes paralelas: 1.123 aprovados, 272 pulados, nenhuma falha.
- **Portões:** `ruff check`, complexidade e automação (testes, harness e imagens) aprovados.
- **Documentação:** `docs-impact` apontou `backend.md`, atualizado, e `architecture.md`, conferido sem necessidade de mudança.

## Limites

- Os testes com PostgreSQL foram pulados porque o Docker local estava parado; ficam com o CI.
- Portões do frontend não executados, pois nada mudou nele.
- Nenhuma chamada ao Gemini real nem teste na tela. O efeito das novas instruções nas respostas reais não foi medido.
- As regras cobrem expressões conhecidas. Uma frase como “quando o preço cair o BestPrice avisa”, sem vírgula, ainda passa pela proteção.
- O diff foi revisado pelo próprio autor; não houve revisão independente.
