# Plano — 0068

## Decisões caras de reverter

1. **Rota nova `POST /api/ai/chat/stream`** em vez de negociar por `Accept` em
   `/api/ai/chat`. A rota JSON fica intacta (AC09). O proxy e o Nginx tratam a rota de stream
   à parte, e o cliente escolhe sem ambiguidade.
2. **Produtor em thread própria, desacoplado da conexão.** Depois de reservar a tentativa, a rota
   inicia uma `threading.Thread` que:
   - abre a própria `Session` com `create_database_engine()`;
   - chama o provedor em stream;
   - salva o resultado com o `complete_chat` existente;
   - publica os eventos numa `asyncio.Queue` do loop da requisição, por
     `loop.call_soon_threadsafe`.

   O corpo da resposta é um gerador assíncrono que só lê essa fila. Assim:
   - a queda de conexão não interrompe a geração nem o salvamento (decisão 1, regra 7);
   - nenhuma thread do pool do AnyIO fica presa esperando o modelo (regra 9);
   - a sessão da requisição já foi devolvida ao pool depois da reserva. A sessão do produtor só
     usa conexão nos commits, e o SQLAlchemy devolve a conexão ao pool depois de cada commit.

   Se o loop já tiver fechado, o produtor ignora a publicação e continua até salvar.
3. **Cliente por `fetch` + `ReadableStream`** com um parser SSE próprio (~40 linhas), sem
   dependência nova. `EventSource` não envia corpo nem é POST.
4. **Gemini `:streamGenerateContent?alt=sse`** no chat. A análise de comparação continua em
   `:generateContent`. O `generate_chat` atual (JSON) passa a consumir o mesmo stream e devolver o
   texto agregado. Assim existe um único caminho de parsing e de fallback para as duas rotas.

## Contrato REST

### `POST /api/ai/chat/stream`

Corpo: igual a `POST /api/ai/chat` (`ChatInput`: `conversation_id | null`, `request_id`,
`message`).

**Respostas sem stream** (status e corpo de erro atuais, `application/json`):

| Status | `code` | Quando |
|---|---|---|
| 401 | `not_authenticated` (atual) | Sem sessão |
| 422 | `validation_error` | Corpo inválido |
| 404 | `research_not_found` | Conversa inexistente ou de outra pessoa |
| 503 | `ai_unavailable` | Assistente desligado |
| 429 | `ai_rate_limited` | Limite diário (com `Retry-After`) |
| 409 | `request_in_progress` | Repetição em andamento há menos de 90 s |
| 504 | `ai_timeout` | Repetição em andamento há 90 s ou mais |
| 409 | `research_conflict` | Identificador com outro conteúdo ou com mais de 24 h |
| status salvo | código salvo | Repetição de tentativa que falhou |
| 503 | `research_unavailable` | Banco indisponível na reserva |

**Resposta em stream** (`200`):

```
Content-Type: text/event-stream; charset=utf-8
Cache-Control: no-cache, no-transform
X-Accel-Buffering: no
Content-Encoding: identity (sem compressão)
```

Eventos, cada um com `event:` e um `data:` com JSON numa linha só:

```
event: delta
data: {"text": "trecho novo"}

event: reset
data: {}

event: done
data: <ChatOutput, idêntico ao JSON de POST /api/ai/chat>

event: error
data: {"error": {"status": 504, "code": "ai_timeout", "message": "…", "retry_after_seconds": null}}
```

- Ordem: `delta* (reset delta*)? (done | error)`. Depois do evento final a conexão é fechada.
- A repetição de uma tentativa concluída responde `200` com um único `done`.
- Um comentário `: ping` a cada 15 s sem eventos mantém a conexão viva atrás de proxies. O
  cliente o ignora.

`POST /api/ai/chat` e `GET /api/ai/capabilities` ficam sem mudança.

## Backend (agente `backend`)

Arquivos exclusivos:

- `app/research/provider.py`:
  - `stream_chat(history) -> Iterator[StreamEvent]`, que produz `Delta(text)`, `Reset()` e, por
    fim, `Generation`;
  - `generate_chat` passa a agregar esse iterador;
  - leitura SSE da resposta do Gemini com `httpx.Client.stream`.
- `app/research/streaming.py` (novo): parser das linhas SSE do Gemini, acumulação, validação
  final e formatação dos eventos SSE de saída (`sse_event(name, data)`).
- `app/research/service.py`:
  - `start_chat_stream(...)`, com a reserva e a repetição no fluxo existente;
  - `run_chat_stream(...)`, executado pelo produtor: gera, chama `complete_chat` e, em caso de
    erro, `fail_attempt`.
- `app/research/routes.py`: rota `async def chat_stream`. A reserva roda em `run_in_threadpool`
  com a `SessionDep`. A rota monta a fila e inicia a thread produtora, ou devolve o `done` da
  repetição, e responde com um `StreamingResponse`.
- `frontend/nginx.conf` (infra local; fica com o backend para não colidir com o frontend):
  `location = /api/ai/chat/stream` com `proxy_buffering off`, `proxy_cache off`,
  `gzip off` e `proxy_read_timeout 60s`.

**Regras de tempo** (regra 3 e AC08):

- cada chamada guarda `deadline = monotonic() + limite`;
- o limite é `min(25, restante_do_orçamento)`;
- a cada trecho recebido, e a cada timeout de leitura do httpx, o código confere o relógio; se o
  prazo estourou, lança `ApiError(504, ai_timeout)` e fecha o stream do httpx;
- o timeout de leitura do httpx é limitado pelo tempo restante, para um servidor em silêncio
  também respeitar o teto;
- com a busca na web ligada, o orçamento é de 50 s no total, e o recomeço exige pelo menos 5 s
  restantes. As constantes atuais ficam as mesmas.

**Validação do stream do Gemini:**

- cada linha `data:` tem um `GenerateContentResponse` parcial;
- o texto de `candidates[0].content.parts[].text` que não seja `thought` vira `Delta`;
- o último trecho traz `finishReason` e `groundingMetadata`;
- ao fim, valem as regras atuais de `parse_response`: `finishReason == STOP`, texto não vazio
  depois de `strip`, até `MAX_RESPONSE_CHARS` e grounding válido por `extract_grounding`;
- passar de `MAX_RESPONSE_CHARS`, ou de 160 kB de bytes recebidos, durante o stream gera
  `ai_invalid_response` imediatamente;
- HTTP 429 vira `ai_rate_limited`, e qualquer outro status diferente de 200 vira
  `ai_unavailable`, antes de qualquer trecho.

O formato precisa ser conferido na documentação oficial
(<https://ai.google.dev/api/generate-content#method:-models.streamgeneratecontent> e
<https://ai.google.dev/gemini-api/docs/grounding>) antes do Red e registrado em
`backend-evidence.md`. O registro inclui:

- em qual trecho chega o `groundingMetadata`;
- se a busca é aceita em stream no modelo `gemini-2.5-flash-lite`;
- o trecho dos termos sobre exibir resposta com busca antes das sugestões. Se isso for proibido,
  com a busca ligada o backend acumula os trechos e envia um único `delta` antes do `done`, e o
  desvio é registrado.

**Fallback:**

- qualquer falha da chamada com busca (HTTP, transporte, timeout dela, resposta inválida ou
  grounding inválido) gera `Reset` e uma nova chamada sem busca;
- se nenhum trecho foi emitido, o `Reset` é emitido mesmo assim, o que é inofensivo e simplifica
  a regra;
- o log continua o atual: status e classe, sem corpo.

**Produtor e falhas:**

- qualquer `ApiError` ou `SQLAlchemyError` no produtor vira `fail_attempt` (quando possível) e um
  evento `error`;
- o `SQLAlchemyError` é mapeado para `research_unavailable` 503;
- exceção inesperada: o produtor registra o log (sem conteúdo), chama `fail_attempt` com
  `ai_unavailable` e emite `error`;
- a thread nunca deixa exceção escapar.

**Testes** (`tests/test_research_stream.py` novo e `test_research_provider.py`):

- provider:
  - parsing de trechos SSE do Gemini por `httpx.MockTransport`;
  - `thought` ignorado;
  - grounding no último trecho;
  - `finishReason` diferente de STOP gera erro;
  - tamanho excessivo gera erro;
  - 429 e 5xx antes do stream;
  - fallback com `Reset` depois de trechos;
  - teto de 25 s com relógio monotônico simulado;
  - orçamento de 50 s sem os 5 s restantes gera `ai_timeout`.
- HTTP:
  - sucesso com ordem `delta… done` e `done` igual ao `GET` da conversa;
  - cabeçalhos;
  - `error` durante o stream sem mensagem salva;
  - erros antes do stream (AC04);
  - cada linha da tabela de repetição;
  - repetição entre as rotas JSON e stream;
  - a cota não aumenta na repetição;
  - a queda de conexão não impede salvar: o cliente fecha depois do primeiro `delta`, o teste
    espera o produtor terminar e confere a conversa salva;
  - AC12: com o produtor bloqueado num `threading.Event`, `GET /api/ai/capabilities` responde,
    usando servidor uvicorn real em thread ou o `TestClient` com stream aberto.
- Os testes existentes de `/ai/chat` continuam verdes (AC09).

## Frontend (agente `frontend`, em paralelo, porque os arquivos não colidem)

Arquivos exclusivos:

- `src/features/research/sse.ts` (novo):
  - `readEvents(response): AsyncIterable<{event, data}>`;
  - parser SSE incremental (linhas `event:`, `data:` e comentários `:`, blocos separados por
    linha vazia, `\r\n` tolerado e UTF-8 por `TextDecoder` com `stream: true`).
- `src/features/research/api.ts`: `researchApi.chatStream(conversationId, requestId, message,
  handlers, signal)`. Ela:
  - faz `fetch('/api/ai/chat/stream')` com `credentials: 'same-origin'`, o mesmo helper de
    `api.ts` e `AbortSignal`;
  - para status diferente de 200 ou `Content-Type` diferente de `text/event-stream`, lança
    `ApiFailure` pelo mesmo caminho dos erros atuais;
  - valida `done` com o `chatResult` existente e `error` com o envelope atual, criando
    `ApiFailure(status, code, message, null, retry_after_seconds)`;
  - quando o corpo termina sem evento final, lança `ApiFailure(0, 'network_error', …)` com a
    mensagem atual de falha de conexão.
- `src/features/research/AssistantPage.tsx`:
  - estado `streaming: string | null`, com o texto parcial;
  - `delta` acrescenta, `reset` zera, `done` limpa o parcial e adiciona as mensagens salvas
    (fluxo atual), e `error` limpa o parcial e segue o tratamento atual de erro (`request_id`
    mantido para status 0 e `request_in_progress`);
  - um `AbortController` por envio é abortado ao desmontar e quando `id` da URL muda por troca de
    conversa (não quando o próprio envio navega para a conversa nova); depois do abort, nenhum
    handler altera o estado;
  - "Preparando uma resposta…" aparece enquanto `busy && streaming === null`;
  - o texto parcial é exibido num `article.ai-message` igual ao existente, mas fora da região
    `aria-live`, com `aria-busy="true"`, para não anunciar cada trecho;
  - a mensagem final entra na lista `aria-live="polite"` existente e é anunciada uma vez;
  - sem animação nova.
- Testes Vitest (`AssistantPage.stream.test.tsx`, `sse.test.ts`, `api.test.ts`):
  - renderização incremental antes do `done`;
  - `reset` descarta o parcial;
  - `error` remove o parcial e mostra a mensagem;
  - fim sem evento final mostra falha de conexão e mantém o `request_id` no reenvio;
  - troca de conversa durante o stream não mostra os trechos;
  - parser com blocos partidos entre chunks e comentário `: ping`;
  - parcial fora do `aria-live`.

O proxy do Cloudflare Pages (`functions/api/[[path]].ts`) já repassa `upstream.body` sem
buffering. A tarefa de frontend confirma que não há `Content-Encoding` reescrito. O proxy do Vite
de desenvolvimento repassa streams por padrão.

## Integração e QA

- **Ponta a ponta local (AC01, AC13a):** Compose com Nginx e o provedor Gemini simulado na
  fronteira HTTP. O simulado é um servidor local que entrega trechos SSE espaçados, apontado por
  uma variável de ambiente só de teste, sem alterar o endpoint padrão. Se essa variável não
  existir, a QA usa o `MockTransport` em teste de integração mais `curl -N` contra o backend com
  provedor de teste. A QA registra:
  - `curl -N` mostrando os trechos com intervalos;
  - os cabeçalhos;
  - a captura do navegador com texto parcial.
- **Stage (AC13b):** pendência pós-release.

## Riscos

- O Gemini em stream com `google_search` pode não ser suportado no `flash-lite` ou ter cota
  diferente. Se não for suportado, com a busca ligada o backend usa `:generateContent` e envia um
  único `delta`, e o desvio é registrado. O backend confere isso antes do Red.
- O teto de 25 s passa a valer para a duração total da chamada, mais rígido que hoje. Uma resposta
  longa e lenta, que hoje passaria, pode virar `ai_timeout`. Isso é aceito porque mantém a janela
  de 90 s segura.
- Threads produtoras não são interrompidas no desligamento do processo. Uma geração em andamento
  num redeploy fica como tentativa `processing` e vence em 90 s, como hoje.
- O middleware `renewed_session_cookie` (`@app.middleware("http")`) envolve respostas em stream.
  O Starlette atual repassa o corpo em stream, e um teste confirma.
