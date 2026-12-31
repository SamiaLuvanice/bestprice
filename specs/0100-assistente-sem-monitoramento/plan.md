# Plano 0100

[Spec](spec.md) · só backend, sem mudança de contrato, dependência ou dados

## Arquivos

| Arquivo | Mudança |
|---|---|
| `backend/app/research/fixed_answers.py` | Textos novos. As respostas de “como monitorar” e “crie um alerta” viram uma só, pois ambas dizem que a função não existe. Regras aceitam mais variações e deixam passar alertas que são recurso de um aparelho. |
| `backend/app/research/guardrails.py` | `SCOPE_NOTICE` novo. `scope_claim` passa a cobrir a função atribuída ao BestPrice e a instrução de uso. |
| `backend/app/research/provider.py` | Fatos do produto nas regras comuns às duas instruções. |
| `backend/tests/test_research_*.py` | Perguntas antigas, variações, perguntas legítimas e respostas da IA. |

## Decisões

- **Fatos telegráficos nas instruções.** `prompt_leak` bloqueia respostas que repetem oito palavras seguidas
  das instruções. Frases completas seriam repetidas pela IA e bloqueadas. Afrouxar essa proteção foi descartado.
- **Bloquear só o que cita o BestPrice.** “Crie um alerta no Google Shopping” é uma orientação válida.
- **Aviso exige um evento de preço.** “Me avisa se a pressão cair” é pergunta sobre um aparelho, não sobre o BestPrice.
- **Função retirada tem verificação própria.** Ela aceita negação antes ou depois e não atravessa a menção a outro serviço.
- **Interface sem mudança.** Os avisos tratam de processamento, retenção e dados não verificados.

## Riscos e reversão

- Falso positivo em pergunta de compra: coberto por testes. Reverter o PR restaura os textos.
- A 0096 altera as mesmas respostas; a que vier depois parte do resultado da outra.
