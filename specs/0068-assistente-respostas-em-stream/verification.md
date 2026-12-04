# Verificação — 0068

Commit verificado: `2311baf` (branch `feature/0068-issue-350-assistente-respostas-stream`). Os
detalhes por camada estão em [backend-evidence.md](backend-evidence.md),
[frontend-evidence.md](frontend-evidence.md) e [qa.md](qa.md).

## Portões

| Escopo | Comando | Resultado |
|---|---|---|
| backend | `TEST_DATABASE_URL=postgresql://…@127.0.0.1:55468/bp_qa4 node .agents/scripts/gates.mjs --scope backend` | exit 0. Lint `All checks passed!`; **728 passed, 4 skipped** (script POSIX no Windows e um plano de execução medido só no PostgreSQL); complexidade sem rank C ou pior |
| frontend | `node .agents/scripts/gates.mjs --scope frontend` | exit 0. Install, lint, **976 testes em 68 arquivos** e build. O frontend é idêntico entre `6240b91` e `2311baf` |
| pesquisa com PostgreSQL real | `pytest tests/test_research_{stream,provider,http,integration}.py` | **130 passed**, nenhum pulado |

Os testes novos de comportamento falharam pelo motivo esperado antes de cada correção (Red → Green
registrado nas evidências de backend e frontend).

## Critérios de aceite

| AC | Situação | Evidência principal |
|---|---|---|
| AC01 | aprovado | Navegador e `curl -N` via Nginx local; teste uvicorn real; `AssistantPage.stream.test.tsx` |
| AC02 | aprovado | `test_stream_sends_deltas_then_done_equal_to_saved_conversation`; Postgres real; tela final igual à conversa recarregada |
| AC03 | aprovado | Erros do provedor e do servidor ao salvar, sem mensagem salva; o frontend remove o parcial |
| AC04 | aprovado | `test_errors_before_the_stream_use_current_http_contract`; 401, 422 e 404 em JSON via Nginx |
| AC05 | aprovado | `test_client_disconnect_does_not_stop_generation_or_saving`; queda via curl e navegador; reenvio com o mesmo `request_id` |
| AC06 | aprovado | Tabela de repetição (5 casos), repetição entre rotas, provedor e cota inalterados |
| AC07 | aprovado com desvio | `reset` e recomeço sem busca (13 casos de falha), mínimo de 5 s. Ver desvio 1 |
| AC08 | aprovado | Testes com servidor real (silêncio, gotejamento, cabeçalhos lentos); I1 `ai_timeout` aos 25,3 s |
| AC09 | aprovado | `test_research_http.py` (33) e `test_research_integration.py` (11) verdes sem alteração |
| AC10 | aprovado | Testes de troca de conversa e de saída da tela; navegador |
| AC11 | aprovado | Parcial fora do `aria-live` e "Preparando…" até o 1º trecho; sem animação nova. Sem leitor de tela real |
| AC12 | aprovado | `test_other_requests_are_served_while_a_stream_waits_for_the_provider`; capabilities em ≤ 30 ms no I1; o pool fica com 0 conexões em uso durante a espera |
| AC13a | aprovado | Cabeçalhos testados; `curl -N` através do `frontend/nginx.conf` real, trechos a ~1,5 s e sem `Content-Encoding` |
| AC13b | aprovado em stage | Primeiro trecho em 4,5 s e conclusão em 19,3 s através do Cloudflare Pages e do Render. Ver "Execução em stage" |
| AC14 | aprovado | Casos exigidos cobertos em backend e frontend |

## Ponta a ponta local (I1)

Montagem:
- Gemini falso na fronteira HTTP, entregando trechos SSE espaçados, com modos de silêncio, `SAFETY` e 429;
- API real sobre PostgreSQL 17 real;
- Nginx 1.27 com o `frontend/nginx.conf` do commit;
- Chromium headless.

Limite: o endpoint do Gemini foi trocado em memória pelo lançador de QA, sem mudar código. O
Gemini real não foi chamado.

## Revisão independente

`arch-reviewer` em quatro rodadas sobre o diff:
1. Achado importante: o teto de 25 s não valia com o provedor em silêncio ou gotejando. Também
   houve menores sobre o stream sem evento final, a falta de teto de threads e o `request_id`
   perdido depois do 200.
2. Menores: tentativa órfã no cancelamento, repetição recusada com o servidor cheio, erro publicado
   diferente do salvo e o vigia começando só depois dos cabeçalhos.
3. Menores: sessão da requisição usada por duas threads, vaga sem dono e legibilidade.
4. Achado importante: a sessão de autenticação segurava uma conexão durante o stream.

Todos foram corrigidos com teste Red → Green. A correção da 4ª rodada (`e7a7c97`) foi revisada
pelo orquestrador. Não restam achados abertos.

## Desvios em relação ao plano

1. **Termos do Google:** com a busca na web ligada, o texto é acumulado e sai num único `delta`
   antes do `done`. Os termos exigem exibir os resultados com busca junto das sugestões e sem
   intercalar conteúdo. Sem busca, e no recomeço sem busca, o texto sai aos poucos. Com
   `AI_WEB_SEARCH_ENABLED=true`, a melhoria de percepção não se aplica às respostas com busca.
2. **Sem `Content-Encoding: identity`:** o cabeçalho é omitido, conforme a RFC 9110. A compressão é
   evitada por `no-transform`, pela ausência de middleware de compressão e por `gzip off` no Nginx.
3. **Teto de concorrência:** no máximo 8 streams simultâneos por processo. Acima disso, a resposta
   é `503 ai_unavailable` antes de reservar cota.
4. **Vigia do teto:** usa a extensão `trace` do httpcore (fixado em 1.0.9 no `uv.lock`). Os testes
   com servidor real protegem contra uma mudança num upgrade, e há log quando o vigia dispara sem
   socket.

## Execução em stage (03/12/2026)

As promoções foram a PR #392 (`45f124d`) e a PR #397 (`bc9292d`). A #397 traz a correção do modelo
da issue #393. Com `gemini-2.5-flash-lite`, a chave nova recebia `404 NOT_FOUND` ("no longer available
to new users") e o stream terminava com `error` `503 ai_unavailable`. Desde a correção, o modelo é
`gemini-3.5-flash-lite`.

Configuração: `AI_ENABLED=true`, `GEMINI_API_KEY` definida no Render e `AI_WEB_SEARCH_ENABLED`
desligado (`GET /api/ai/capabilities` mostrou `enabled: true`, `model: gemini-3.5-flash-lite`,
`web_search: false`).

Medição feita no navegador autenticado, por `fetch` em `https://bestprice-stage.pages.dev/api/ai/chat/stream`
(Pages Function → Render), com uma mensagem nova pedindo uma resposta longa:

| Medida | Resultado |
|---|---|
| Status e cabeçalhos | `200`, `text/event-stream`, `Cache-Control: no-cache, no-transform`, sem `Content-Encoding` |
| Cabeçalhos recebidos | 3,8 s (inclui o despertar e a reserva) |
| Primeiro `delta` | **4,5 s** |
| Último `delta` / `done` | 18,3 s / **19,3 s** |
| Eventos | 36 `delta` e 1 `done`, em 38 leituras de rede espaçadas no tempo, sem acúmulo na borda |
| Resposta | 3.749 caracteres, grounding `null` (sem busca) |
| Conversa recarregada | 2 mensagens; o texto salvo é igual ao do `done`, que é igual à junção dos trechos |

AC13b aprovado. A busca do Google em stream não foi exercitada no Stage: no
`gemini-3.5-flash-lite` ela não tem plano gratuito, e a busca continua desligada.

## Pendências

- Busca do Google em stream no Stage: não exercitada, porque não tem plano gratuito no `gemini-3.5-flash-lite` (issue #393).
- Não houve teste com leitor de tela real (AC11). Acompanhado pela spec 0069 (Issue #403), que
  corrige as divergências apontadas na revisão e registra o teste manual em
  [`specs/0069-anuncio-resposta-leitor-de-tela/verification.md`](../0069-anuncio-resposta-leitor-de-tela/verification.md).
- Observações de QA sem impacto nos critérios:
  - O-1: cerca de 120 ms sem conteúdo ao remontar a conversa nova;
  - O-2: em conversa nova, a mensagem da pessoa só aparece depois do `done`. Já era assim antes.
