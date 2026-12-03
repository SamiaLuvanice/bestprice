# Evidência frontend — 0068

Worktree `.worktrees/feature-0068-issue-350-assistente-respostas-stream`, branch
`feature/0068-issue-350-assistente-respostas-stream`, 03/12/2026. Dependências instaladas com
`npm ci` na worktree. Os dados são simulados na fronteira HTTP: `fakeApi` com `Response` e
`ReadableStream` reais do Node 22 no Vitest. O backend real não foi exercitado nesta etapa; o
ponta a ponta fica na tarefa I1.

## Escopo implementado

- **F1:** `frontend/src/features/research/sse.ts`, com `readEvents(body, signal?)`. É um parser
  SSE incremental, sem dependência nova:
  - linhas `event:` e `data:`, com várias linhas `data` unidas por `\n`;
  - blocos separados por linha em branco;
  - `\r\n`, `\r` e `\n` aceitos, inclusive com `\r` e `\n` em pedaços diferentes da rede;
  - comentários `:` (`: ping`) ignorados;
  - UTF-8 decodificado por `TextDecoder` com `stream: true`;
  - um bloco sem a linha em branco final é descartado, como no padrão SSE;
  - com o `signal` abortado, o leitor é cancelado e nenhum evento novo é entregue.
- **F2:** `researchApi.chatStream(conversationId, requestId, message, handlers, signal)` em
  `frontend/src/features/research/api.ts`:
  - faz `POST /api/ai/chat/stream` com o mesmo corpo de `/ai/chat`, pelo helper `send` de
    `frontend/src/api.ts`, com `credentials: 'same-origin'` e o `AbortSignal`;
  - `frontend/src/api.ts` ganhou `requestStream`, que trata status diferente de 200 pelo mesmo
    `failureFrom` dos erros JSON. Um 200 sem `text/event-stream` vira `invalid_response`;
  - também ganhou `streamFailure`, que converte o `error` (`{"error": {status, code, message,
    retry_after_seconds}}`) em `ApiFailure(status, code, message, null, retry_after_seconds)`.
    Um envelope sem `status` entre 400 e 599 vira `invalid_response`;
  - e ganhou `networkFailure` e `invalidResponse`, que reaproveitam as mensagens atuais;
  - `delta` exige `text` em string, e `done` é validado com o `chatResult` existente;
  - um evento desconhecido é ignorado, por compatibilidade futura;
  - corpo encerrado sem evento final ou leitura interrompida viram
    `ApiFailure(0, 'network_error', 'Não foi possível conectar ao BestPrice. Tente novamente.')`.
- **F3:** `frontend/src/features/research/AssistantPage.tsx`:
  - estado `streaming: string | null`;
  - `delta` acrescenta texto, e `reset` volta a `null`, o que mostra de novo "Preparando uma
    resposta…" até o próximo trecho;
  - `done` limpa o parcial e segue o fluxo atual: acrescenta as mensagens salvas, aumenta
    `revision` e navega para a conversa nova;
  - `error` e falha de conexão limpam o parcial e seguem o tratamento atual. O `request_id` é
    mantido para status 0 e `request_in_progress`;
  - cada envio cria um `AbortController`. Um efeito com dependência `[id]` aborta a leitura no
    desmonte e na troca de conversa;
  - na prática, a `ResearchArea` remonta a página por `key={location.key}`, então a troca de
    conversa também desmonta a página;
  - a navegação feita pelo próprio envio só acontece depois do `done`, quando abortar não tem
    efeito;
  - os handlers e o pós-`await` conferem `active && !signal.aborted` antes de alterar o estado.
- **Acessibilidade (regra 11):**
  - o parcial aparece num `article.ai-message` com o mesmo cabeçalho "BestPrice IA";
  - esse cartão fica dentro de um `div.assistant-messages` com `aria-busy="true"` e sem
    `aria-live`, fora da `section` `aria-live="polite"`. Assim os trechos não são anunciados um
    a um;
  - o `div` reutiliza a classe existente para herdar a tipografia do Figma (`assistant.css`)
    sem CSS novo;
  - a mensagem final entra na `section` com `aria-live` e é anunciada uma vez;
  - "Preparando uma resposta…" (`role="status"`) aparece enquanto `busy && streaming === null`;
  - não há animação nova.
- **Despertar da API (0061/0062):** o aviso de despertar existe só na verificação de sessão e
  na disponibilidade de cadastro (`useSessionCheck`, `useSignupAvailability`). O envio do chat
  não usava esse mecanismo antes desta spec e continua sem usar.

## Proxy do Cloudflare Pages

Leitura de `frontend/functions/api/[[path]].ts`, sem alteração.

- **Observação:** o proxy devolve `new Response(upstream.body, { status, statusText,
  headers })`, repassando o `ReadableStream` sem lê-lo inteiro.
- **Observação:** os cabeçalhos são uma cópia dos de `upstream.headers`, sem os
  `x-bestprice-*`. Não há `Content-Encoding` reescrito nem compressão adicionada pelo código.
- **Inferência:** como o backend responde sem compressão e com
  `Cache-Control: no-cache, no-transform`, o proxy não acumula o stream. O comportamento real
  da borda (buffering ou compressão da Cloudflare) só é comprovável no Stage, conforme o AC13b.

## Red → Green

- **F1.** Comando: `npx vitest run src/features/research/sse.test.ts`.
  - Red: os 7 testes falharam com `expected [] to deeply equal [...]`. O stub não emitia
    eventos.
  - Green: 7 testes passaram.
- **F2.** Comando: `npx vitest run src/features/research/api.test.ts`.
  - Red: os 9 testes novos falharam contra o stub, que lançava "chatStream ainda não
    implementado". Exemplos: `expected Error ... to match object { status: 429, ... }`,
    `... to be an instance of ApiFailure` e `... to match object { status: 0, ... }`.
  - Os 14 testes já existentes passaram.
  - Green: 23 testes passaram (`src/features/research/` inteiro: 39 testes).
- **F3.** Comando: `npx vitest run src/features/research/AssistantPage.stream.test.tsx`.
  - Red: os 6 testes falharam pelo motivo esperado. A página ainda chamava `POST /api/ai/chat`:
    `rotas não previstas no dublê da API: expected [ 'POST /api/ai/chat' ]` e
    `expected [] to have a length of 1` (nenhum stream aberto).
  - Na primeira execução Green, 1 teste falhou por erro do próprio teste: o regex `/^Sem busca$/`
    era aplicado ao cartão inteiro, que inclui "BestPrice IA". A asserção foi corrigida para olhar
    o parágrafo do texto e usar o aviso real de grounding indisponível.
  - Green: 6 testes passaram.

Casos cobertos em `AssistantPage.stream.test.tsx`:

- renderização incremental antes do `done`, com parcial fora do `aria-live`, `aria-busy` e
  mensagem final anunciada uma vez;
- `reset` descarta o parcial e volta a "Preparando…";
- `error` remove o parcial, mostra a mensagem e conserva o rascunho;
- queda de conexão mostra a falha de conexão, e o reenvio usa o mesmo `request_id`;
- troca de conversa durante o stream não mostra os trechos restantes e cancela a leitura;
- sair da tela aborta o `signal` do fetch e cancela o corpo.

## Testes existentes migrados

`src/assistant.test.tsx` e `src/research.test.tsx` simulavam `POST /api/ai/chat` a partir da
tela. A tela passou a usar a rota de stream, então:

- as rotas simuladas mudaram para `/api/ai/chat/stream`;
- os 200 de sucesso viraram `sseReply(['done', ...])`, um helper novo em
  `src/test/fakeApi.ts`, ao lado de `sseStream()`;
- erros HTTP (429, 503 e 409) continuam como JSON, como manda o contrato;
- nenhuma asserção de comportamento mudou.

## Portões

Comando: `node .agents/scripts/gates.mjs --scope frontend`, executado depois da última alteração
de código do frontend. Saiu com código 0.

```text
Test Files  68 passed (68)
     Tests  973 passed (973)
Sem vestígios do catálogo em dist (5 marcadores conferidos).
Fontes conforme em dist: Geist Mono latin/latin-ext 400–600, sem base64.

Resumo dos portões:
  ✔ frontend:install       40.3s
  ✔ frontend:lint          10.0s
  ✔ frontend:test          142.0s
  ✔ frontend:build         21.6s
```

- O build mantém o aviso preexistente de chunk acima de 500 kB, que não foi introduzido aqui.
- Numa execução anterior de `npx vitest run` com a suíte inteira, antes da migração dos testes
  existentes, falharam os 5 testes que ainda simulavam `/api/ai/chat`. Esse era o resultado
  esperado.
- Na mesma execução, também falharam 2 testes sem relação com a mudança:
  - `src/dashboard/detail.test.tsx > ... confirma a ação sem alterar a URL e cancela sem DELETE`;
  - `src/navigation/routes.test.tsx > preserva o destino protegido durante login e recarga`.
- Esses 2 testes passaram na execução dos portões acima, que rodou a suíte inteira. Tratei como
  instabilidade sob carga, sem investigação adicional.

## Desvios e limites

- Arquivos fora da lista exclusiva, alterados por necessidade:
  - `frontend/src/api.ts`: exports `requestStream`, `streamFailure`, `networkFailure` e
    `invalidResponse`, para reutilizar o helper e o tratamento de erro, como pede o plano;
  - `frontend/src/test/fakeApi.ts`: helpers `sseReply` e `sseStream`;
  - `frontend/src/assistant.test.tsx` e `frontend/src/research.test.tsx`: migração das rotas
    simuladas.
- A interface não usa mais `researchApi.chat`. A função continua exportada, porque a rota JSON
  segue no contrato (AC09), mas não tem mais chamador na SPA.
- Não houve verificação no navegador real nem contra o backend real; isso fica com I1 e QA.
- Nenhum CSS foi alterado e não há elemento visual novo. O parcial reutiliza as classes
  `assistant-messages` e `ai-message`. Não rodei a suíte visual Playwright porque não há estado
  visual estável novo com baseline.

## Correção da revisão independente: idempotência depois do 200

**Achado.** Um evento malformado no meio do stream virava `ApiFailure` com status 200. O status
diferente de 0 fazia a tela descartar o `request_id`. Como o servidor pode ter concluído e salvo,
o reenvio criaria uma tentativa nova e gastaria cota de novo.

**Correção.** Qualquer dado fora do contrato depois de o stream abrir passa a usar
`brokenStream()` em `frontend/src/api.ts`, que cria `ApiFailure(0, 'invalid_response', 'A API
respondeu com dados inválidos.')`. Com status 0, a tela mantém o `request_id`, como na queda de
conexão. Os casos cobertos são:

- `delta` sem texto em string;
- JSON inválido;
- `done` fora do contrato;
- `error` sem `status` entre 400 e 599.

Não mudou:

- eventos `error` válidos do servidor seguem o tratamento anterior;
- falhas antes do stream seguem o tratamento anterior: status diferente de 200 ou 200 sem
  `text/event-stream`.

**Red.** Comandos `npx vitest run src/features/research/api.test.ts` e
`npx vitest run src/features/research/AssistantPage.stream.test.tsx`.

- Em `api.test.ts`, 4 testes falharam: `expected Error: A API respondeu com dados inválido…
  to match object { status, code }`. O status era 200, não 0.
- Em `AssistantPage.stream.test.tsx`, o teste "mantém o request_id no reenvio quando o stream
  aberto traz dados inválidos" falhou: `expected '1e1847e7-…' to be '17961167-…'`. O reenvio
  gerava outro `request_id`.

**Green.** `npx vitest run src/features/research/` passou com 48 testes.

**Portões.** `node .agents/scripts/gates.mjs --scope frontend` saiu com código 0:

- `Test Files 68 passed (68)`;
- `Tests 976 passed (976)`;
- install, lint, test e build passaram.

**`aria-busy`, item opcional da revisão.** O `div` do parcial não tem `aria-live`, então
`aria-busy="true"` não tem efeito sobre anúncios. Mantive o atributo porque é inofensivo e
sinaliza "ocupado" a tecnologias assistivas que o expõem ao navegar. Quem evita o anúncio trecho
a trecho é a ausência de `aria-live`.
