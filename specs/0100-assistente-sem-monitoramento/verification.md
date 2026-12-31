# Verificação 0100

**31/12/2026.** Implementação da [#533](https://github.com/SamiaLuvanice/bestprice/issues/533); textos aprovados pela responsável pelo produto em 31/12/2026.

## Critérios

| Critério | Evidência em `backend/tests/test_research_scope.py` |
|---|---|
| AC01, AC02 | `test_product_questions_have_a_fixed_answer` e `test_product_texts_do_not_point_to_retired_features` |
| AC03, AC04 | `test_blocks_actions_the_chat_does_not_perform`: promessas da 0095 e frases novas sobre o BestPrice, o favorito e as páginas retiradas |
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

## Revisão independente e QA

A primeira versão (`7a5b159`) não foi aprovada. A revisão e a QA, feitas por agentes separados, mostraram que AC04 e AC06
não estavam cumpridos e que AC02 e AC07 tinham lacunas: promessas como “No BestPrice, você pode criar alertas” eram exibidas,
recusas corretas eram bloqueadas, perguntas sobre outros serviços recebiam texto fixo e “Monitore o iPhone 15” perdeu o seu.

As regras foram reestruturadas, com as frases dos relatórios como testes:

- **Red:** 91 falhas e 136 aprovados. **Green:** 276 aprovados em `test_research_scope.py` e `test_research_guardrails.py`.
- **Suíte do backend**, em seis partes: 1.219 aprovados, 272 pulados, nenhuma falha. Lint e complexidade aprovados.
- **Custo:** até 7 ms por resposta de 8 mil caracteres e 0,21 ms por pergunta, em entradas repetitivas.

A segunda revisão (`43d0301`) achou duas regressões: “No seu caso, posso monitorar…” voltou a ser exibida, e “Quero criar um
monitoramento” perdeu o texto fixo. As duas foram corrigidas, com outros sete grupos menores de frases.

- **Red:** 32 falhas e 227 aprovados. **Green:** 308 aprovados nos dois arquivos.
- **Suíte do backend:** 1.251 aprovados, 272 pulados, nenhuma falha. Lint e complexidade aprovados.

A terceira revisão (`08fef03`) aprovou a entrega, sem achado que bloqueie o merge.

## Limites

- Os testes com PostgreSQL foram pulados porque o Docker local estava parado; ficam com o CI.
- Portões do frontend não executados, pois nada mudou nele.
- Nenhuma chamada ao Gemini real nem teste na tela. O efeito das novas instruções nas respostas reais não foi medido.
- As regras cobrem expressões conhecidas. “Quero ser avisado quando o preço cair” ainda vai para a IA, e “A plataforma monitora os preços”, sem citar o BestPrice, não é bloqueada.
- Ainda escapam “Você receberá um alerta do BestPrice”, “Você será avisado pelo BestPrice”, “Se o preço cair o BestPrice avisa” e “Vou te avisar quando chegar a R$ 500”.
- Pode haver engano em frases raras: “link simbólico que não funciona” recebe o texto de link recusado, e “Como ativar o monitoramento do sono no relógio?” recebe o de monitoramento. São bloqueadas sem necessidade “No Amazon, crie alertas e compare no BestPrice”, “Defina seu preço-alvo e procure ofertas no BestPrice” e “Configurar alertas deixou de existir no BestPrice”.

## Integração

O [PR #545](https://github.com/SamiaLuvanice/bestprice/pull/545) entrou em `develop` em 31/12/2026 (`5179865`), e o
[CI pós-merge](https://github.com/SamiaLuvanice/bestprice/actions/runs/52977285323) passou.
