# Verificação — 0069

Branch `feature/0069-issue-403-leitor-de-tela-stream`, Issue #403.

## Red

`npx vitest run src/features/research/AssistantPage.a11y.test.tsx` antes da correção: 4 falhas pelos
motivos esperados.

- Região de anúncio ausente (`expected null not to be null`) nos testes de conversa nova, troca de
  conversa e erro.
- Histórico dentro de `aria-live`
  (`expected 'VocêPergunta antigaBestPrice IARespos…' not to match /Pergunta antiga|Resposta antiga/`).

## Green

- `npx vitest run src/features/research/`: 5 arquivos, 54 testes verdes (6 da 0069 e os 7 da 0068
  ajustados ao novo contrato de anúncio).
- `node .agents/scripts/gates.mjs --scope frontend` (exit 0): `eslint .` verde;
  69 arquivos e 982 testes verdes; `tsc -b && vite build` e as checagens de catálogo e fontes
  verdes.

## Revisão independente (`arch-reviewer`)

Nenhum bloqueador para produção. Tratamento dos achados:

1. **StrictMode apagaria o anúncio na conversa nova** (dev). Não se reproduziu: com uma sonda
   temporária no cleanup, o React 19.3 só simulou a desmontagem na montagem inicial
   (`PROBE cleanup /app/assistant false`), e o teste com `<StrictMode>` passou. Mesmo assim, a
   limpeza saiu do ciclo de vida da página com `key`. Agora a `ResearchArea` limpa a região a cada
   `location.key`, exceto quando o envio pede para manter o anúncio. Ficou um teste com e outro
   sem StrictMode.
2. **Resposta fica no DOM, fora do `<main>`, até o próximo envio:** pode ser lida de novo no modo de
   navegação. Fica como ponto de observação do AC06 (passo 5), sem temporizador, para não arriscar
   cortar o anúncio.
3. **Anúncios concorrentes após a navegação** ("Carregando conversa…" e foco no título): incluído
   no roteiro do AC06.
4. **Testes:**
   - `liveText()` passou a considerar `role=status|log|alert`;
   - saíram a asserção redundante e a dependência do texto duplicado;
   - entrou o teste de ida e volta entre telas.

## Critérios de aceite

| AC | Status | Evidência |
|---|---|---|
| AC01 | aprovado (automatizado) | `anuncia a primeira resposta de uma conversa nova…`: região vazia antes do envio, mesmo nó depois de `/app/assistant/c9`, com a resposta |
| AC02 | aprovado (automatizado) | mesmo teste e o primeiro teste da 0068: "Preparando…" até o 1º trecho, sem trecho na região, parcial sem `aria-live`/`aria-busy`, resposta anunciada uma vez |
| AC03 | aprovado (automatizado) | `não anuncia o histórico ao abrir uma conversa existente` |
| AC04 | aprovado (automatizado) | `limpa o anúncio pendente e ignora o envio anterior ao trocar de conversa` |
| AC05 | aprovado (automatizado) | `anuncia o erro do stream como alerta e limpa o anúncio pendente` |
| AC06 | **pendente** | teste manual com leitores de tela (roteiro abaixo) |
| AC07 | aprovado | pendência da 0068 aponta para esta verificação; o resultado manual entra aqui |

## Conferência no Chrome sem leitor de tela (04/12/2026)

**Não substitui o AC06:** não houve leitor de tela. Esta conferência só confirma, num navegador
real, o que a região de anúncio contém em cada momento.

**Montagem:**
- Chrome do desktop via extensão, frontend desta branch em `vite` dev (com `React.StrictMode`, de
  `main.tsx`) em `127.0.0.1:18473`.
- `/api` aponta para uma API falsa local em Node (`scratchpad/e2e0069/fake_api.mjs`, fora do
  repositório). Ela entrega 4 `delta` espaçados em 1,5 s (ou 3 s com "lenta") e depois `done`; com
  "erro", 2 `delta` e depois `error 504 ai_timeout`.
- Backend e Gemini reais não foram exercitados; esta spec não muda o backend.
- Um `MutationObserver` injetado na página registrou, com horário, cada mudança em
  `[aria-live], [role=status], [role=log], [role=alert]`. Cada nó recebeu um número fixo (`#n`),
  o que permite ver se o mesmo nó sobrevive à navegação.

**Resultados (log resumido):**

1. **Conversa nova** (`/app/assistant`):

   ```text
    0.00s /app/assistant         #1 assistant-announcer «»
   11.38s /app/assistant         #1 «Preparando uma resposta…»
   12.61s /app/assistant         #1 «»                          (1º trecho)
   18.66s /app/assistant/c-nova-5 #1 «Resposta de BestPrice IA: Para estudar, …»
   ```

   - Aprovado: o mesmo nó `#1` sobrevive à navegação para a conversa criada, sob StrictMode.
   - **Observação:** 80 ms depois, a página recriada insere por cerca de 40 ms três `role=status`
     já com texto: "Carregando conversa…", "Verificando disponibilidade do assistente…" e
     "Carregando conversas recentes…". Esses avisos já existiam antes da 0069. O AC06 deve
     conferir se algum leitor os anuncia por cima da resposta.
2. **Conversa existente:**
   - ao abrir "Conversa antiga", a região é limpa (o anúncio anterior sai);
   - o histórico não fica em nenhuma região viva (`historyInsideLive: false`, lista sem
     `aria-live`);
   - ao enviar, a sequência é "Preparando…" (69,00 s), vazio (70,19 s) e a resposta (76,22 s).
   - Aprovado.
3. **Erro:** a sequência é "Preparando…", vazio no 1º trecho e, aos 100,85 s, um nó novo
   `#8 role=alert «A IA demorou para responder. Tente novamente.»`, com a região vazia. Aprovado.
4. **Troca de conversa durante o stream** ("lenta", troca para "Outra conversa" depois do 1º
   trecho): a região continua vazia. Nos 10 s seguintes, até o fim do stream antigo, nada da
   conversa anterior aparece em região nenhuma nem na tela. Aprovado.
5. **Posição:**
   - a região fica depois do `<main>` e fora dele, com `sr-only` (1×1 px,
     `clip: rect(0,0,0,0)`);
   - nenhum `aria-busy="true"` na página;
   - a resposta fica na região até o próximo envio ou a próxima navegação. O AC06 confirma se o
     modo de navegação a lê de novo.

Console: nenhum erro desde o início da captura. A captura começou no fim do roteiro, então esse
resultado não cobre a carga da página.

## Roteiro manual (AC06)

Pré-requisitos: aplicação local desta branch (ou Stage depois da promoção) com o assistente
habilitado; uma conta com ao menos uma conversa salva.

Para cada combinação — NVDA + Chrome (Windows) e VoiceOver + Safari (macOS ou iOS):

1. **Conversa nova:** abrir `/app/assistant`, digitar uma pergunta e enviar.
   - Esperado: ouvir "Preparando uma resposta…".
   - Esperado: silêncio enquanto o texto aparece aos poucos.
   - Esperado: ouvir "Resposta de BestPrice IA: …" uma única vez, depois da troca de endereço.
   - Observar se a leitura do título da conversa (foco após navegação) ou "Carregando conversa…"
     corta a resposta.
2. **Conversa existente:** abrir uma conversa salva. Esperado: o histórico **não** é lido
   automaticamente. Enviar uma pergunta e conferir os mesmos três itens do passo 1.
3. **Erro durante o stream:** provocar uma falha (por exemplo, derrubar a rede depois do primeiro
   trecho, pelo DevTools → Network → Offline). Esperado: a mensagem de erro é anunciada.
4. **Troca de conversa durante o stream:** enviar uma pergunta e, antes do fim, abrir outra conversa
   em "Conversas recentes". Esperado: nada da conversa anterior é anunciado depois.
5. **Modo de navegação depois da resposta:** ler a página até o fim com as setas e anotar se a
   resposta é lida uma segunda vez depois do formulário (região de anúncio).

Registrar abaixo, por combinação: leitor e versão, navegador e versão, sistema, passos executados e
resultado (aprovado ou divergência observada).

| Leitor (versão) | Navegador (versão) | Sistema | Passos | Resultado |
|---|---|---|---|---|
| NVDA ( ) | Chrome ( ) | Windows ( ) | 1–5 | pendente |
| VoiceOver | Safari ( ) | macOS/iOS ( ) | 1–5 | pendente |

## Pendências

- AC06: execução manual pela responsável; o ambiente do agente não tem leitor de tela.
