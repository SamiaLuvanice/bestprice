# Evidência do backend — 0068

## B1 — Documentação oficial consultada (03/12/2026)

As URLs do plano redirecionam (301) para `aistudio.google.com`. As páginas lidas foram:

| Fonte | O que diz (citação) | Conclusão |
|---|---|---|
| <https://aistudio.google.com/api-reference/generate-content> (destino de `ai.google.dev/api/generate-content#method:-models.streamgeneratecontent`) | Lista `POST /v1beta/models/{model}:streamGenerateContent` ("Generates a streamed response from the model"). Sobre `groundingChunks`: "When streaming, this only contains the grounding chunks that have not been included in the grounding metadata" de respostas anteriores. `groundingMetadata`: "This field is populated for `GenerateContent` calls." `Part.thought`: "Indicates if the part is thought from the model." | O stream existe para o modelo. As fontes podem chegar **divididas entre trechos** (cada trecho traz só as novas). A página não diz em qual trecho chega `groundingMetadata`. |
| <https://aistudio.google.com/docs/text-generation?generate-content=true> | Exemplo REST: `.../models/<modelo>:streamGenerateContent?alt=sse` com `--no-buffer`; "The response body contains a stream of" `GenerateContentResponse`; cada resposta tem `responseId`. | Formato confirmado: SSE, cada `data:` é um `GenerateContentResponse` parcial. |
| <https://aistudio.google.com/docs/google-search?generate-content=true> (destino de `ai.google.dev/gemini-api/docs/grounding`) | Tabela de modelos: "Gemini 2.5 Flash-Lite \| ✔️". `searchEntryPoint`: "Contains the HTML and CSS to render the required Search Suggestions." Não menciona streaming. | A busca é suportada no `gemini-2.5-flash-lite`. A doc não confirma nem proíbe `google_search` em `streamGenerateContent`. |
| <https://aistudio.google.com/docs/terms#grounding-with-google-search> | "will only display the Grounded Results with the associated Search Suggestion(s) to the end user who submitted the prompt" e "will not modify, or intersperse any other content with, the Grounded Results or Search Suggestions". | Exibir o texto da chamada com busca aos poucos, antes de as sugestões existirem, seria exibir Grounded Results sem as sugestões. **Desvio do plano aplicado.** |

Fontes não oficiais (só para contexto, não usadas como base): crates Rust `tt-provider-gemini` e `opi-ai`
em docs.rs descrevem o mesmo formato `data:` e o `finishReason` no último trecho.

### Decisões tomadas a partir do B1

1. **Endpoint de chat:** `:streamGenerateContent?alt=sse` lido com `httpx.Client.stream`. Cada bloco
   SSE é um `GenerateContentResponse`. A comparação continua em `:generateContent`.
2. **`groundingMetadata` em qualquer trecho:** como a doc não fixa o trecho e diz que
   `groundingChunks` é incremental, o backend **acumula** o grounding de todos os trechos
   (concatena `groundingChunks` e `webSearchQueries`, guarda o último `searchEntryPoint`) e valida o
   resultado com o `extract_grounding` atual, ao fim. Funciona tanto se tudo vier no último trecho
   quanto se vier repartido.
3. **Desvio previsto no plano (termos):** com a busca na web ligada, a chamada com busca é lida em
   stream (vale o teto de 25 s por duração total), mas os trechos são acumulados e o backend envia
   **um único `delta` antes do `done`**, só depois da validação do grounding. O recomeço sem busca
   (que não tem Grounded Results) é enviado aos poucos. Sem a busca ligada, a resposta é enviada aos
   poucos. O contrato SSE não muda.
4. **Suporte de `google_search` em stream no `flash-lite`:** não documentado explicitamente. Se a
   API recusar, a chamada com busca falha antes do primeiro trecho e o fallback sem busca já cobre o
   caso (`reset` + resposta sem busca, grounding `unavailable`). Pendência: confirmar com chave real
   no Stage (AC13b).

## B2 e B3 — provider em stream, teto de 25 s e orçamento de 50 s

Testes em `backend/tests/test_research_provider.py` (os testes de chat existentes passaram a simular
o Gemini em SSE; a análise de comparação continua em `:generateContent`).

- **Red:** `uv run pytest -q tests/test_research_provider.py` (só com os tipos `Delta`, `Reset` e
  `Generation` criados) → `42 failed, 15 passed`. Motivos: 33× `AttributeError: 'GeminiProvider'
  object has no attribute 'stream_chat'`; 6× `JSONDecodeError` (o `generate_chat` ainda chamava
  `:generateContent` e lia JSON, mas o provedor simulado responde SSE); 3× `IndexError: pop from
  empty list` (o caminho antigo do orçamento consultava o relógio de outro jeito).
- **Green:** o mesmo comando → `57 passed`.
- Cobertura: trechos partidos em pedaços de 7 bytes (UTF-8 incluído), `thought` ignorado,
  grounding acumulado entre trechos, validação final igual à atual (STOP, vazio, sem candidato,
  formato inválido, JSON inválido), limite de 8000 caracteres e de 160 kB durante o stream, 429 e
  outros status antes do stream, erros de transporte, recomeço com `Reset` para 13 tipos de falha
  da chamada com busca (incluindo falha depois de trechos e `MAX_TOKENS`), log sem dados privados,
  teto de 25 s com relógio monotônico simulado (stream que continua depois de 25 s vira
  `ai_timeout`), chamada com busca que estoura 25 s recomeça com `min(25, restante)` e orçamento
  sem 5 s restantes vira `ai_timeout`.

## B4 e B5 — rota `POST /api/ai/chat/stream`

Testes em `backend/tests/test_research_stream.py`.

- **Red:** `uv run pytest -q tests/test_research_stream.py` (só a dependência `producer_sessions`
  criada) → `20 failed, 1 skipped`. Motivo: a rota não existia (`404 Not Found` em todos os casos,
  `AttributeError: ... has no attribute 'PING_SECONDS'` no teste do ping). O pulado é o teste
  PostgreSQL sem `TEST_DATABASE_URL`.
- **Green:** o mesmo comando → `20 passed, 1 skipped`. Com PostgreSQL real (container descartável
  `postgres:17-alpine`):
  `TEST_DATABASE_URL=postgresql://bp:***@127.0.0.1:55468/bp_test uv run pytest -q tests/test_research_stream.py tests/test_research_integration.py`
  → `32 passed` (nenhum pulado).
- Cobertura: `delta… done` com `done` igual ao `GET` da conversa; cabeçalhos
  (`text/event-stream; charset=utf-8`, `no-cache, no-transform`, `X-Accel-Buffering: no`, sem
  `Content-Encoding` mesmo com `Accept-Encoding: gzip`); `reset` repassado e grounding
  `unavailable` no `done`; `error` do provedor durante o stream sem mensagem salva e tentativa
  `failed` (repetição devolve o mesmo erro em JSON); `retry_after_seconds` no `error` de cota;
  conversa excluída durante a geração; falha do banco ao salvar (`research_unavailable`, sem
  detalhe interno); exceção inesperada (log só com a classe); erros antes do stream em JSON (401,
  422, 404 inexistente e de outra pessoa, 503 desligado, 429 com `Retry-After`); cada linha da
  tabela de repetição; repetição entre `/ai/chat` e `/ai/chat/stream` nos dois sentidos; cota sem
  aumento na repetição.
- **Servidor uvicorn real em thread** (o `TestClient` acumula o corpo inteiro e não serve para
  medir entrega parcial):
  - queda de conexão: o cliente lê o primeiro `delta` e fecha; o produtor estava parado num
    `threading.Event`; depois de liberado, a tentativa fica `completed` e a conversa tem as duas
    mensagens; nenhum log `ERROR` (AC05, lado servidor);
  - AC12: com o produtor parado, cinco `GET /api/ai/capabilities` respondem 200;
  - o primeiro `delta` chega ao cliente antes do fim da geração, passando pelo middleware
    `renewed_session_cookie` (confirma o risco do plano);
  - comentário `: ping` com o intervalo reduzido por monkeypatch.
- Rota JSON `/api/ai/chat`: `tests/test_research_http.py` e `tests/test_research_integration.py`
  continuam verdes sem alteração (AC09).

## B6 — Nginx local

`frontend/nginx.conf` ganhou `location = /api/ai/chat/stream` com `proxy_buffering off`,
`proxy_cache off`, `gzip off`, `proxy_http_version 1.1` e `proxy_read_timeout 60s`.

- `docker run --rm nginx:alpine nginx -t` com o arquivo montado → `syntax is ok`.
- Fumaça com `nginx:1.27-alpine` (a mesma imagem do `frontend/Dockerfile`) diante de um servidor
  SSE local que envia três trechos com 1 s de intervalo:
  `curl -sN -H 'Accept-Encoding: gzip' -X POST http://127.0.0.1:18069/api/ai/chat/stream` mostrou
  os trechos chegando com cerca de 1 s de intervalo, `Content-Type: text/event-stream`,
  `Cache-Control: no-cache, no-transform` e nenhum `Content-Encoding`. O ponta a ponta com o backend
  real fica na tarefa I1.

## B7 — Portões

`TEST_DATABASE_URL=… node .agents/scripts/gates.mjs --scope backend` → `backend:install`,
`backend:lint` (`All checks passed!`), `backend:test` (`707 passed, 4 skipped`; depois das correções da revisão, `715 passed, 4 skipped`) e
`backend:complexity` (nenhum bloco novo rank C ou pior; `GeminiStream.feed` foi de CC 11 para rank B
com a extração de `visible_text`) verdes.

## Desvios e riscos

- **Desvio (termos do Google):** com a busca ligada, a resposta da chamada com busca sai num único
  `delta` antes do `done`. Só o recomeço sem busca e o modo sem busca são entregues aos poucos.
- **`Content-Encoding: identity`:** o plano lista o cabeçalho como "sem compressão". A RFC 9110
  desaconselha `identity` em `Content-Encoding`; o backend não envia o cabeçalho, e o teste
  confirma a ausência mesmo com `Accept-Encoding: gzip`. Compressão é evitada por `no-transform`,
  pela ausência de middleware de compressão e pelo `gzip off` no Nginx.
- **Teto em silêncio (corrigido na revisão):** a primeira versão só conferia o prazo por evento
  completo, e o revisor mostrou com servidor real (teto de 2 s) `ai_timeout` em 3,86 s com silêncio
  e em 26,33 s com gotejamento. Agora o teto de 25 s vale de fato (ver "Correções da revisão").
- **`google_search` em stream no `flash-lite`:** não documentado; se for recusado, o fallback cobre.
  Confirmar com chave real no Stage (AC13b).
- O hook do pre-commit guarda e restaura arquivos não preparados (`frontend/src`, do agente
  frontend) durante os commits do backend; nada foi incluído nos commits do backend.

## Correções da revisão independente

1. **Teto de 25 s com provedor em silêncio ou gotejando** (`provider.py`, `streaming.py`).
   - Cada chamada em stream tem um vigia (`Watchdog`, `threading.Timer` cancelado no `finally`) que
     no prazo derruba o socket da resposta (`shutdown`; no Windows também `close`, porque lá o
     `shutdown` não acorda a leitura bloqueada). O erro de leitura resultante vira `504 ai_timeout`.
   - O prazo é conferido a cada pedaço bruto de bytes (`sse_data(..., on_bytes)`), não só por
     evento completo.
   - **Red:** `uv run pytest -q tests/test_research_provider.py -k total_cap` (servidor HTTP real,
     `CALL_TIMEOUT_SECONDS=2.0` por monkeypatch) → `2 failed`: silêncio `2.99 s` e gotejamento
     `7.90 s` contra o teto de 2 s. **Green:** `2 passed` (2,28 s e 2,06 s por teste, incluindo a
     subida do servidor).
   - Script do revisor (`silence_probe.py`) depois da correção: silêncio `ai_timeout` em 2,02 s e
     gotejamento em 2,01 s no Windows. Num container `python:3.13-slim` (Linux, como o Render): 2,00 s
     nos dois casos, só com `shutdown`.
   - O prazo também vale antes dos cabeçalhos pelo timeout do httpx, `min(25, restante)`.
2. **Stream sempre termina** (`routes.py`, `service.py`).
   - A leitura da fila tem teto total `STREAM_MAX_SECONDS = 90` e termina com `error` `ai_timeout`.
   - O produtor abre a sessão dentro do `try` e publica o evento final num `finally`, inclusive em
     `BaseException` (que depois é relançada).
   - **Red:** `AttributeError` (sem `STREAM_MAX_SECONDS`), `RuntimeError: private` escapando do
     produtor e nenhum evento publicado com `KeyboardInterrupt`. **Green:** passam.
3. **Concorrência** (`routes.py`): `MAX_CONCURRENT_STREAMS = 8` com `BoundedSemaphore`. Cheio,
   a rota responde `503 ai_unavailable` em JSON antes de reservar a cota e a tentativa. A vaga é
   devolvida no fim do produtor, na repetição e em erro antes do stream.
   - **Red:** `AttributeError` (sem `STREAM_SLOTS`). **Green:** passam.

Resultado: `uv run pytest -q tests/test_research_stream.py` → `26 passed, 1 skipped`;
`TEST_DATABASE_URL=… node .agents/scripts/gates.mjs --scope backend` → lint verde,
`715 passed, 4 skipped`, complexidade sem bloco rank C ou pior.

## Segunda revisão — achados menores

1. **Cancelamento durante a reserva** (`routes.py`): a reserva e o início do produtor rodam numa
   tarefa protegida por `asyncio.shield`. Se a thread não iniciar, a vaga volta e a tentativa fica
   `failed` com `ai_unavailable`.
   - **Desvio:** o pedido citava `anyio.CancelScope(shield=True)`. Testei essa versão: com um
     `Task.cancel()` nativo durante o `run_in_threadpool`, o produtor não nasceu (teste vermelho).
     Com `asyncio.shield`, o teste passa.
   - **Red** (rota anterior): `condition not reached`, a tentativa ficou `processing` e o provedor
     não foi chamado. Também `AttributeError: ... no attribute 'start_producer'`.
2. **Repetição com o servidor cheio:** a rota consulta a tentativa antes de pegar a vaga (só
   leitura). A repetição não usa vaga e responde como hoje.
   - **Red:** `503` em vez de `done` com a capacidade cheia.
3. **Erro final do produtor** (`service.py`): o erro final só é trocado quando nada foi
   registrado. Em falha ao abrir a sessão ou em `BaseException`, a tentativa é marcada como falha
   com sessão nova (melhor esforço).
   - **Red:** `research_unavailable` publicado no lugar do `ai_timeout` salvo, e tentativa sem
     `error` nos casos de sessão e `KeyboardInterrupt`.
4. **Vigia desde a conexão** (`provider.py`): o vigia começa antes de abrir o stream e recebe o
   socket pelo `trace` do httpcore (`connect_tcp` e `start_tls`). Conexão, espera dos cabeçalhos e
   leitura cabem no mesmo teto.
   - **Red:** cabeçalhos gotejando com teto de 2 s → `8.31 s`. **Green:** `2.01 s`.
   - Checagem com TLS real (`https://www.example.com`): o vigia capturou o `SSLSocket` e o corte
     gerou `ReadError`, que a chamada converte em `ai_timeout`.

Resultado: `tests/test_research_stream.py` → `32 passed, 1 skipped`;
`tests/test_research_provider.py` → `60 passed`;
`TEST_DATABASE_URL=… node .agents/scripts/gates.mjs --scope backend` → lint verde,
`722 passed, 4 skipped`, complexidade sem bloco rank C ou pior.

## Terceira revisão

1. **Sessão da reserva** (`routes.py`): a reserva roda dentro da tarefa protegida com uma sessão
   própria (`producer_sessions`). A `SessionDep` da requisição, que o FastAPI fecha no
   cancelamento, não é mais usada pela rota de stream; a autenticação usa a sessão dela.
   - **Red:** com a sessão da requisição substituída por um objeto que falha em qualquer uso, a
     rota falhou com `request session used by the stream route: scalar`.
   - **Green:** sucesso, repetição e 404 passam sem tocar nessa sessão.
   - O teste do produtor sem sessão passou a falhar só a segunda sessão aberta (a do produtor),
     porque a reserva também usa a fábrica `producer_sessions`.
2. **Posse única da vaga:** `StreamSlot` pega no máximo uma vaga, transfere a posse ao produtor e
   devolve uma vez só (`release` idempotente). A regra está comentada na classe.
   - Se a pré-checagem viu uma tentativa que a limpeza removeu antes da reserva, `open_stream`
     pega a vaga. Sem vaga, responde 503 `ai_unavailable` e marca a tentativa como falha.
   - **Red:** a capacidade passou de 2 para 3, porque o produtor devolveu uma vaga que não tinha
     pegado. No caso sem vaga, o stream foi aberto mesmo assim.
3. **Logs:** o `done_callback` registra só a classe de uma exceção inesperada (não `ApiError`). O
   vigia avisa quando o teto dispara sem socket capturado, também sem conteúdo.
   - **Red:** nenhum log em cada caso.

Resultado: `tests/test_research_stream.py`, `tests/test_research_provider.py` e
`tests/test_research_http.py` → `130 passed, 1 skipped`.
`TEST_DATABASE_URL=… node .agents/scripts/gates.mjs --scope backend` → lint verde,
`727 passed, 4 skipped`, complexidade sem bloco rank C ou pior.

## Quarta revisão — conexão presa pela autenticação

- **Problema:** no FastAPI 0.142, as dependências com `yield` de escopo `request` só são desmontadas
  depois do último byte do `StreamingResponse`. A sessão usada por `current_user` mantinha uma
  conexão do pool durante todo o stream.
- **Correção:** a rota de stream autentica com `stream_user`, cuja sessão é
  `Depends(get_session, scope="function")` e é fechada logo depois da autenticação. A renovação do
  cookie é confirmada dentro de `current_user`, antes do fechamento, e o middleware reenvia o cookie.
- **Red:** com servidor uvicorn real, autenticação real por cookie e o produtor parado esperando o
  modelo: `engine.pool.checkedout()` → `1` (esperado `0`).
- **Green:** `0` com o stream aberto; o `done` chega; a resposta traz `Set-Cookie` com a sessão
  renovada; `expires_at` gravado no banco.
- **Resultado:** `tests/test_research_stream.py` e `tests/test_research_http.py` → `70 passed,
  1 skipped`. `TEST_DATABASE_URL=… node .agents/scripts/gates.mjs --scope backend` → lint verde,
  `728 passed, 4 skipped`, complexidade sem bloco rank C ou pior.
