# QA de aceite — 0068 (Issue #350)

Data: 03/12/2026. Papel: `.agents/agents/qa.md`. Worktree
`.worktrees/feature-0068-issue-350-assistente-respostas-stream`, branch
`feature/0068-issue-350-assistente-respostas-stream`.

## SHA verificado

A branch recebeu commits de correção de revisão durante a QA (16f4172 → c2ea236 → 145ee23 →
3042bfc → 6240b91 → 97eb110 → a756e7e → 3b41e80 → 938823e → 91bf05e → e7a7c97 → 2311baf).
Para não medir código em mudança, cada rodada usou uma cópia limpa do commit, feita com
`git archive <SHA> | tar -x` no scratchpad, e um banco de teste próprio no container descartável
`bp0068-pg` (`postgres:17-alpine`, porta 55468).

- **Resultado final válido para o SHA `2311baf`**: portões do backend e ponta a ponta completo
  (curl e navegador).
- O frontend não mudou entre `6240b91` e `2311baf`. A conferência foi feita com
  `git diff --quiet 6240b91 2311baf -- frontend`. Assim, os portões do frontend e o `dist` de
  `6240b91` valem para `2311baf`.
- Se entrar código novo depois de `2311baf`, esta QA precisa ser repetida no trecho alterado.

## Portões

| SHA | Comando | Resultado |
|---|---|---|
| 2311baf | `TEST_DATABASE_URL=postgresql://bp:***@127.0.0.1:55468/bp_qa4 node .agents/scripts/gates.mjs --scope backend` | exit 0. `backend:install`, `backend:lint` (`All checks passed!`), `backend:test` (**728 passed, 4 skipped**) e `backend:complexity` (nenhum bloco rank D ou pior) |
| 6240b91 (frontend idêntico a 2311baf) | `node .agents/scripts/gates.mjs --scope frontend` | exit 0. `frontend:install`, `frontend:lint`, `frontend:test` (**68 arquivos, 976 testes passed**) e `frontend:build` (só o aviso preexistente de chunk > 500 kB) |
| 6240b91 | `uv run pytest -q tests/test_research_stream.py tests/test_research_provider.py tests/test_research_http.py tests/test_research_integration.py` (PostgreSQL real) | **130 passed**, nenhum pulado |
| 16f4172 | `uv run pytest -v -rs` (mesmos 4 arquivos, PostgreSQL real) | 122 passed. Lista nominal usada no mapeamento abaixo |

Os 4 testes pulados do backend não têm relação com a spec:

- `tests/test_stage_start.py` usa `skipif(os.name == "nt")`, porque o script POSIX só roda na
  imagem Linux;
- `tests/test_dashboard_queries.py:369` mede plano de execução só no PostgreSQL.

Rodadas intermediárias também ficaram verdes:

- backend: 707 passed em 16f4172, 715 em 6240b91, 722 em 3b41e80 e 727 em 91bf05e;
- frontend: 973 em 16f4172.

**Observação sobre uma rodada descartada.** Uma execução dos portões do backend no checkout da
worktree ficou parada em cerca de 70% com `FF F`. Ela rodava contra o banco `bp_test`,
compartilhado com outros agentes, enquanto commits e um arquivo de teste não commitado mudavam
o código. Interrompi essa execução. Nas cópias limpas, com banco próprio, a falha não se
repetiu. Por inferência, a causa foi concorrência no ambiente, não o produto. Não houve
diagnóstico além disso.

## I1 — Ponta a ponta local

### Montagem (simulação, não serviço real)

- **Gemini simulado na fronteira HTTP:** um servidor Python local
  (`scratchpad/e2e/fake_gemini.py`, porta 18470) responde a
  `POST /v1beta/models/gemini-2.5-flash-lite:streamGenerateContent?alt=sse` com blocos
  `data: {GenerateContentResponse}` espaçados no tempo. Os modos são escolhidos pelo texto da
  mensagem:
  - normal: 4 trechos a cada 1,5 s;
  - `lenta`: 4 s entre trechos;
  - `demorada`: 9 s entre trechos;
  - `silencio`: 1 trecho e depois 40 s parado;
  - `falha`: trechos e depois `finishReason: SAFETY`;
  - `erro429`: responde 429;
  - `busca` com `tools`: trecho e depois `SAFETY`; a chamada sem busca responde normal.
- **Limite:** o código de produção não tem ponto de injeção para o endpoint do Gemini.
  - Sem alterar código, o lançador `scratchpad/e2e/run_backend.py` troca em memória
    `app.research.provider.STREAM_ENDPOINT` e sobe `uvicorn` com `app.main:app` real.
  - Assim, valem de verdade: rota, middleware, `httpx`, thread produtora, PostgreSQL, cota e
    idempotência.
  - O Gemini real não foi exercitado.
- **Nginx:** `nginx:1.27-alpine`, a imagem do `frontend/Dockerfile`, com o `frontend/nginx.conf`
  do commit montado sem alteração. Usa `--add-host backend:host-gateway` e a API em `:8000`.
  O mesmo Nginx serve o `dist` gerado pelo portão do frontend.
- **Banco:** `bp_e2e` no `bp0068-pg`, com `alembic upgrade head` e uma conta criada por
  `provision_user`. O banco foi apagado ao fim; os volumes de outros projetos não foram tocados.
- **Navegador:** Chromium headless do Playwright (`scratchpad/e2e/browser.mjs`), com login real
  via `/api/auth/login` e acesso a `http://127.0.0.1:18080/app/assistant`.

### Resultados em 2311baf, via Nginx

Fonte: log `scratchpad/e2e/suite-2311baf.log`. Os horários são do relógio local; cada linha tem
cerca de 30 ms de atraso do `date`.

1. **`curl -N` com `Accept-Encoding: gzip, br`.** Os trechos chegaram com intervalos de cerca
   de 1,5 s:

   ```text
   15:20:52.601 HTTP/1.1 200 OK
   15:20:52.704 Content-Type: text/event-stream; charset=utf-8
   15:20:52.741 Transfer-Encoding: chunked
   15:20:52.814 cache-control: no-cache, no-transform
   15:20:52.941 event: delta      ("Olá! ")
   15:20:54.445 event: delta      ("Esta resposta ")
   15:20:55.955 event: delta      ("chega em ")
   15:20:57.450 event: delta      ("quatro partes.")
   15:20:57.539 event: done
   ```

   - Não há `Content-Encoding`.
   - O `X-Accel-Buffering: no` do backend é consumido pelo Nginx, como esperado; sem o Nginx ele
     aparece (rodada direta em 16f4172).
   - O `GET /api/ai/conversations/{id}` devolveu as mesmas duas mensagens do `done`.
2. **Teto de 25 s.** As duas requisições começaram às 15:20:58.088:
   - **gotejando:** 3 `delta` e depois `error` `504 ai_timeout` às 15:21:23.394 (25,3 s);
   - **silêncio:** 1 `delta`, `: ping` às 15:21:13.677 (15 s) e `error` `504 ai_timeout` às
     15:21:23.370 (25,3 s);
   - as duas tentativas ficaram `failed ai_timeout`, e nenhuma conversa foi salva;
   - em 16f4172, antes da correção 145ee23, o caso gotejando terminava só aos 27 s, quando
     chegava o trecho seguinte. Depois da correção o teto vale para a duração total.
3. **Erro do provedor depois de trechos:** `delta`, `delta` e `error`
   `{"status":502,"code":"ai_invalid_response","message":"O assistente retornou uma resposta inválida. Tente novamente."}`.
   - A repetição do mesmo `request_id` respondeu `502 application/json`, sem stream.
   - A tentativa ficou com 0 mensagens salvas e estado `failed ai_invalid_response`.
   - Em 16f4172, o 429 do provedor gerou `error` `429 ai_rate_limited` com
     `retry_after_seconds: 60`.
4. **Queda do cliente, AC12 e repetição em andamento:**
   - `curl --max-time 2` recebeu `delta` ("Olá! ") e caiu com exit 28;
   - durante a geração, 3× `GET /api/ai/capabilities` responderam `200` em 15 a 30 ms;
   - a repetição do mesmo envio respondeu `409 request_in_progress` em JSON;
   - "Recentes" ainda não continha a conversa nova;
   - às 15:22:18.520 a tentativa ficou `completed`, e o `GET` da conversa mostrou as duas
     mensagens;
   - `backend9.log` registrou 0 linhas `ERROR` ou `Traceback`.
5. **Repetições sem provedor e sem cota:**
   - antes: 5 chamadas ao provedor e cota diária 5;
   - a repetição na rota de stream trouxe **1 evento** (`done`), e esse `done` é igual ao JSON
     de `POST /api/ai/chat` para o mesmo `request_id` (comparado em Python: `True`);
   - o mesmo `request_id` com outro conteúdo respondeu `409 research_conflict` em JSON;
   - depois: 5 chamadas e cota 5, sem mudança.
6. **Navegador** (log `scratchpad/e2e/browser5.log`, capturas em `scratchpad/e2e/shots5/`):
   - **Fluxo 1, incremental:**
     - "Preparando uma resposta…" aparece e, 0,35 s depois, surge o parcial "Olá! ";
     - o parcial cresce a cada cerca de 1,5 s;
     - a mensagem final aparece em 4,97 s;
     - o parcial fica fora de `aria-live` (`partialInsideLive: false`), dentro de
       `div[aria-busy=true]`;
     - o texto final é igual ao da página recarregada (`iguais: true`);
     - houve 1 chamada ao provedor.
   - **Fluxo 2, troca de conversa (AC10):**
     - com o parcial "Olá! " na tela, houve troca na SPA (`pushState` + `popstate`) para a
       conversa anterior;
     - em cerca de 110 ms a tela mostrou só a conversa anterior;
     - nos 14 s seguintes nenhum trecho restante apareceu ("Esta resposta…" não surgiu);
     - a linha `trechos exibidos após a troca? true` do log vem da amostra tirada 1 ms depois
       do `pushState`, antes do novo render. Não é vazamento.
   - **Fluxo 3, queda com a pessoa na página (AC05):**
     - com o parcial na tela, `docker kill` derrubou o Nginx;
     - em cerca de 0,6 s o parcial sumiu e apareceu o alerta "Não foi possível conectar ao
       BestPrice. Tente novamente.";
     - o Nginx voltou e, 14 s depois, um clique em "Enviar mensagem" mostrou a resposta salva;
     - nesse fluxo o provedor foi chamado **1 vez**, porque o reenvio usou o mesmo
       `request_id` e recebeu a repetição;
     - o console teve só `net::ERR_INCOMPLETE_CHUNKED_ENCODING`, esperado pela queda
       provocada.
   - Capturas do fluxo 1: `shots5/fluxo1b-parcial.png` (parcial "Olá!" no cartão "BestPrice IA"),
     `shots5/fluxo1-final.png` e `shots5/fluxo1-recarregada.png`.
7. **Recomeço sem busca (AC07).** Rodada em 6240b91, com `AI_WEB_SEARCH_ENABLED=true`, via Nginx:
   - a chamada com busca falhou com `SAFETY` depois de 2 trechos;
   - o cliente recebeu `reset` às 15:03:34.468, cerca de 1,9 s depois do início;
   - em seguida vieram 4 `delta` espaçados e o `done` com
     `"grounding":{"status":"unavailable",...}`;
   - o log registrou `Pesquisa na web indisponível; nova tentativa sem busca: status=200 motivo=ai_invalid_response`.

   Os trechos da chamada com busca não chegam ao cliente. Isso segue o desvio do B1, previsto
   no plano por causa dos termos do Google. Por isso o `reset` nunca precisa apagar texto com
   busca já exibido. Esta rodada não foi repetida em 2311baf, porque `provider.py` só mudou no
   vigia do teto e o caminho de recomeço é coberto por 13 casos parametrizados e pelos testes
   de orçamento.
8. **Erros antes do stream via Nginx** (16f4172):
   - sem sessão: `401 unauthenticated`;
   - mensagem vazia: `422 validation_error`;
   - conversa inexistente: `404 research_not_found`;
   - todos em `application/json`, sem stream.

## Critérios de aceite

| AC | Situação | Evidência |
|---|---|---|
| AC01 | **aprovado** | Navegador via Nginx, fluxo 1: primeiro trecho em 0,35 s, conclusão em 4,97 s (I1 item 6). `curl -N` com intervalos de cerca de 1,5 s (item 1). Teste `test_research_stream.py` com uvicorn real: o primeiro `delta` chega antes do fim. Frontend: `AssistantPage.stream.test.tsx::mostra a resposta aos poucos fora da região anunciada e anuncia só a mensagem salva` |
| AC02 | **aprovado** | `test_research_stream.py::test_stream_sends_deltas_then_done_equal_to_saved_conversation`, `::test_reset_is_forwarded_and_done_carries_grounding` e `::test_real_postgres_stream_persists_in_producer_session_and_replays`. I1: `done` = `GET` da conversa; tela final = tela recarregada |
| AC03 | **aprovado** | `test_research_stream.py::test_provider_error_during_stream_ends_with_error_and_saves_nothing`, `::test_rate_limit_from_provider_keeps_retry_after_in_error_event`, `::test_conversation_deleted_during_generation_ends_with_error`, `::test_database_failure_while_saving_ends_with_research_unavailable` e `::test_unexpected_producer_failure_is_logged_without_content_and_ends_with_error`. Frontend: `AssistantPage.stream.test.tsx::remove o texto parcial e mostra o erro do stream, conservando a mensagem`. I1 item 3: 0 mensagens salvas |
| AC04 | **aprovado** | `test_research_stream.py::test_errors_before_the_stream_use_current_http_contract` (401, 422, 404 inexistente e de outra pessoa) e `::test_disabled_assistant_and_quota_respond_before_the_stream` (503 e 429 com `Retry-After`). I1 item 8 via Nginx |
| AC05 | **aprovado** | `test_research_stream.py::test_client_disconnect_does_not_stop_generation_or_saving` (uvicorn real, sem log `ERROR`). Frontend: `AssistantPage.stream.test.tsx::mostra falha de conexão quando o stream cai e repete com o mesmo request_id`. I1 item 4 (curl) e item 6, fluxo 3 (navegador com Nginx derrubado; reenvio sem segunda chamada ao provedor) |
| AC06 | **aprovado** | `test_research_stream.py::test_replay_table_responds_without_stream` com 5 casos: falhou 502, em andamento 409, 90 s ou mais 504, outro conteúdo 409 e mais de 24 h 409. Também `::test_replay_of_completed_attempt_is_a_single_done_without_provider_or_quota` e `::test_replay_works_across_json_and_stream_routes`. I1 item 5: 1 `done`, igual ao JSON, sem chamada nem cota |
| AC07 | **aprovado, com desvio registrado** | `test_research_provider.py::test_grounding_failure_resets_and_retries_once_without_tools` (13 casos, inclusive falha depois de trechos), `::test_grounded_call_past_25_seconds_resets_and_falls_back_with_remaining_budget`, `::test_fallback_receives_only_the_remaining_total_budget` e `::test_fallback_is_skipped_when_less_than_5_seconds_remain`. Frontend: `AssistantPage.stream.test.tsx::descarta o texto parcial no recomeço sem busca na web`. I1 item 7. Desvio do B1: a resposta com busca sai num único `delta` antes do `done`, então o texto com busca nunca é exibido parcialmente |
| AC08 | **aprovado** | `test_research_provider.py::test_call_that_keeps_streaming_past_25_seconds_times_out` e `::test_stream_within_25_seconds_completes`, mais os testes com servidor HTTP real de silêncio e gotejamento (145ee23 e 97eb110). I1 item 2 com relógio real: `ai_timeout` em 25,3 s nos dois casos, nada salvo |
| AC09 | **aprovado** | `tests/test_research_http.py` (33) e `tests/test_research_integration.py` (11) verdes. I1: `POST /api/ai/chat` devolve o mesmo JSON do `done` |
| AC10 | **aprovado** | Frontend: `AssistantPage.stream.test.tsx::não mostra trechos do envio anterior depois de trocar de conversa` e `::cancela a leitura do stream ao sair da tela do assistente`. I1 item 6, fluxo 2 |
| AC11 | **aprovado** | Frontend: `AssistantPage.stream.test.tsx::mostra a resposta aos poucos fora da região anunciada e anuncia só a mensagem salva` (parcial fora do `aria-live`, `aria-busy`, final anunciado uma vez). No navegador: `partialInsideLive: false`; "Preparando uma resposta…" (`role=status`) até o primeiro trecho. O diff não tem CSS nem animação nova. Não houve teste com leitor de tela real |
| AC12 | **aprovado** | `test_research_stream.py::test_other_requests_are_served_while_a_stream_waits_for_the_provider` (uvicorn real, produtor parado). I1 item 4: 3× `GET /api/ai/capabilities` 200 em até 30 ms durante a geração |
| AC13a | **aprovado** | `test_research_stream.py::test_stream_headers_disable_cache_compression_and_proxy_buffering`. I1 item 1 via `nginx.conf` real: `text/event-stream`, `no-cache, no-transform`, sem `Content-Encoding` mesmo com `Accept-Encoding: gzip, br`, trechos espaçados. `nginx -T` mostra `proxy_buffering off` e `gzip off` |
| AC13b | **pendente (pós-release)** | Depende da promoção para Stage com a IA habilitada. Deve ficar registrado em `verification.md` como pendência pós-release. A QA não exercitou Render nem Cloudflare. O suporte de `google_search` em stream no `flash-lite` também só se confirma com chave real |
| AC14 | **aprovado** | Backend: sucesso, erro do provedor, recomeço, teto de tempo e repetição (testes acima, 728 no total). Frontend: incremental, recomeço, erro, queda de conexão e troca de conversa (`AssistantPage.stream.test.tsx`), mais `sse.test.ts` (7) e `api.test.ts` (rota de stream) |

## Bugs e observações

Nenhum bug de produto foi reproduzido em `2311baf`.

- **B-1 (corrigido por outro agente durante a QA, em c2ea236).** Depois de um `done` inválido num
  stream já aberto, o reenvio usava um `request_id` novo, o que permitiria uma segunda chamada
  ao provedor e cota em dobro.
  - Observei só o teste vermelho não commitado
    (`AssistantPage.stream.test.tsx::mantém o request_id no reenvio quando o stream aberto traz dados inválidos`):
    `expected 'b4638c76-…' to be 'b856c676-…'`.
  - Em 6240b91 e nos SHAs seguintes, a suíte do frontend passou com esse teste (976).
- **O-1 (baixa, UX).** Numa das quatro rodadas no navegador (3b41e80, fluxo 1), houve cerca de
  120 ms entre a limpeza do parcial e o surgimento da mensagem final, sem parcial e sem
  mensagem na tela. Causa provável, por inferência: em conversa nova, o `done` navega para
  `/app/assistant/{id}` e a página remonta. Não afeta AC02.
- **O-2 (produto, fora do escopo).** Numa conversa nova, a mensagem da própria pessoa só aparece
  depois do `done`; durante o stream a tela mostra a saudação e o parcial
  (`fluxo1b-parcial.png`). Era assim antes da spec, porque as mensagens entram juntas na
  conclusão.
- **O-3 (doc).** A tabela de erros do `plan.md` lista o 401 como `not_authenticated (atual)`,
  mas a API responde `unauthenticated`. O comportamento é o atual; só o texto do plano diverge.
- **O-4.** O Nginx consome `X-Accel-Buffering` e não o repassa ao cliente. Isso é esperado e
  inofensivo.

## Limites desta QA

- O Gemini real não foi chamado; a fronteira HTTP foi simulada. A troca do endpoint foi feita em
  memória pelo lançador de QA, sem mudança de código.
- Stage, Render e Cloudflare Pages não foram exercitados: é o AC13b. O proxy
  `functions/api/[[path]].ts` foi avaliado só pela leitura do frontend-evidence.md.
- O recomeço no navegador real não foi capturado; foi visto por curl e por teste Vitest.
- Não houve leitor de tela real. A acessibilidade foi conferida por atributos no DOM.
- CI, PR, Project e release não foram verificados nesta QA.

Os scripts de apoio ficam fora do repositório, no scratchpad da sessão: `fake_gemini.py`,
`run_backend.py`, `provision.py`, `suite.sh` e `browser.mjs`.
