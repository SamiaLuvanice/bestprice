# Plano da 0079 — [Issue #441](https://github.com/SamiaLuvanice/bestprice/issues/441)

Contrato da [spec](spec.md) para o chat do BestPrice IA.

## Contrato HTTP

Todas as rotas usam o cookie da sessão atual e limitam o acesso ao titular. Instantes em UTC
com sufixo Z. Preservar a renovação de sessão e os limites de cota e concorrência da 0068.

### POST /api/ai/chat/stream

Manter o JSON `{conversation_id: UUID | null, request_id: UUID, message: string}` com mensagem
de 1 a 2.000 caracteres após aparar espaços. Preservar 200 `text/event-stream`,
`Cache-Control: no-cache, no-transform`, `X-Accel-Buffering: no`, sem compressão.
Manter comentário `: ping` após 15 s sem eventos. O ping indica conexão viva.

Novo evento opcional, com uma linha de dados JSON e linha vazia final.

```text
event: progress
data: {"stage":"generating"}

```

| stage | Quando publicar uma vez por tentativa | Texto visível |
|---|---|---|
| `generating` | Ao iniciar a geração original aceita | Gerando resposta… |
| `retrying_without_search` | Após `reset`, somente ao iniciar a segunda chamada permitida | Continuando sem pesquisa na web… |
| `verifying` | Ao receber a geração completa, antes da verificação de saída e das fontes | Verificando resposta… |

Os valores são fechados e não levam texto livre. Ignorar etapas futuras desconhecidas.
Um evento conhecido com corpo malformado encerra a leitura como resposta inválida.
O cliente anterior já ignora eventos desconhecidos. Não publicar progresso no replay.

Sequência de sucesso nova: `generating → [reset → retrying_without_search] → verifying → delta → done`.
O `reset` mantém o formato `{}`. Se o orçamento acabar após o reset, segue erro sem aviso
de nova geração. Qualquer falha anterior à conclusão resulta em um único `error` terminal.
Só emitir `delta` com `{"text":"…"}` após verificar e confirmar a transação. No novo cliente
aguardar `done` para exibir a mensagem com as fontes. Um replay concluído traz apenas `done`.
Manter o POST /api/ai/chat JSON e o corpo de `done` idênticos a `ChatOutput` da 0068.

### GET /api/ai/chat/requests/{request_id}

UUID no caminho, sem corpo ou mensagem. Respostas JSON com `Cache-Control: private, no-store`.
Somente leitura da tentativa de chat do titular, independente da disponibilidade atual da IA.

| HTTP | Resposta e condição |
|---|---|
| 200 | `ChatOutput` salvo com `request_id`, `conversation_id`, `user_message`, `assistant_message` (inclui grounding) e `expires_at` |
| 202 | `{"request_id":"<uuid>","state":"processing","retry_after_seconds":2}` e `Retry-After: 2` para tentativa em andamento há menos de 90 s |
| 401 | `unauthenticated` se a sessão não for válida |
| 404 | `research_not_found`, mesma mensagem “Pesquisa não encontrada.” para ausência, outra conta, comparação, exclusão, conversa expirada ou tentativa com idade ≥ 24 h |
| 422 | `validation_error` para UUID inválido |
| 503 | `recovery_unavailable` exclusivamente para indisponibilidade transitória da consulta, inclusive ao validar a sessão no banco. Mensagem “Não foi possível consultar a resposta agora.” e `Retry-After: 2` |
| 504 | `ai_timeout` para tentativa ainda pendente com idade ≥ 90 s, sem modificar seu estado |
| Falha registrada | Reproduzir status, código seguro, mensagem e espera originais conforme tabela abaixo, depois de verificar titularidade e validade |

### Erros e compatibilidade

Antes do stream e na consulta, seguir o envelope JSON atual. Exemplo de erro sem campo inválido.

```json
{"error":{"code":"research_not_found","message":"Pesquisa não encontrada.","fields":[],"tracked_product_id":null,"retry_after_seconds":null}}
```

Em validação, cada item de `fields` contém `field`, `code` e `message` seguros. Se a espera for
informada em segundos inteiros, incluir `Retry-After` no HTTP. Após abrir o SSE, manter
`error` com `{"error":{"status":504,"code":"ai_timeout","message":"A resposta demorou demais. Tente novamente.","retry_after_seconds":null}}`.
Nunca devolver entrada bruta, detalhes internos ou trechos bloqueados.

| HTTP ou status equivalente | Códigos do envio e das falhas aplicáveis |
|---|---|
| 401, 404 | `unauthenticated`, `research_not_found` respectivamente |
| 409 | `request_in_progress` ou `research_conflict` no envio |
| 422 | `validation_error` ou `ai_guardrail_blocked` |
| 429 | `ai_rate_limited` |
| 502 | `ai_invalid_response` |
| 503 | `ai_unavailable`, `ai_guardrail_unavailable` ou `research_unavailable` |
| 504 | `ai_timeout` |

## Recuperação no navegador

1. Iniciar um prazo monotônico de 90 s no envio. Manter um único envio ativo por tela.
   O aviso inicial segue a 0069. Progresso muda o texto visual da espera. Pings e etapas não
   alimentam a região de anúncio. Não atrasar a conclusão para tornar uma etapa visível.
2. Falha de transporte, 30 s sem cabeçalhos desde o envio, fim sem terminal ou 30 s sem atividade
   após abrir o SSE interrompem a leitura e iniciam recuperação. Contar comentários de ping como
   atividade antes de descartá-los. Um cancelamento intencional, erro HTTP do envio, evento terminal ou
   violação do contrato não dispara recuperação. A falha de transporte não equivale a HTTP 503.
3. Anunciar “Recuperando resposta…” uma vez. Consultar o GET depois de 1, 2, 4 e então 8 s
   repetidos, contados desde a falha ou o término da consulta anterior. Usar o maior intervalo
   entre o previsto e a espera mínima indicada para 202 ou 503 `recovery_unavailable`. Não sobrepor consultas. Abortar cada
   consulta em 5 s ou no prazo global, o que vier primeiro. Repetir apenas em 202, 503 `recovery_unavailable`, queda de rede
   ou timeout local da consulta. Um 503 salvo, inclusive `research_unavailable`, é definitivo. Um 404, inclusive se a reserva ainda não estiver visível,
   encerra a recuperação e permite nova tentativa manual. Nunca reenviar POST automaticamente.
4. Tanto no 202 quanto no 200 e em `done`, validar o formato e a correspondência do
   `request_id` antes de agir. No sucesso conferir também a conversa quando conhecida.
   Em divergência, interromper, manter a chave original, apresentar somente erro seguro e
   descartar o conteúdo. Um envio com resposta 2xx de tipo inválido ou sem corpo também
   preserva a chave para reenvio manual, pois a gravação pode ter ocorrido. Em 200 ou `done` válido, concluir uma única vez.
   Usar o mesmo caminho para atualizar o histórico, navegar e anunciar. Em 401, encerrar
   a sessão na interface conforme o fluxo existente. Outros erros mostram a mensagem segura.
   Ao esgotar o prazo, avisar “Não foi possível confirmar a resposta. Tente novamente.”
   Preservar o texto e o identificador por até 24 h desde o envio original na mesma tela se o
   resultado for incerto, inclusive 404 de recuperação e 409 `request_in_progress` do envio (que também pode indicar outra tentativa na conversa). O 409 `research_conflict` encerra o uso da chave conflitante. Reenvio manual
   idêntico nesse período reutiliza a chave. Texto alterado ou falha definitiva inicia outra
   tentativa apenas por ação explícita. Nunca recomeçar automaticamente o prazo de recuperação. Atingir 90 s cancela
   inclusive uma leitura ou consulta em curso. Na retomada da aba, verificar o prazo antes
   de iniciar qualquer consulta ou aceitar sucesso tardio.
5. Abortar leitura, esperas e consultas ao desmontar, trocar de sessão ou conversa. Ignorar
   callbacks após cancelamento ou conclusão. Não persistir a pergunta no navegador.

## Decisões e componentes

- Em `backend/app/research/`, tipar progresso em `streaming.py`, sinalizar início real da
  segunda chamada em `provider.py`, publicar etapas em `service.py` e serializar em `routes.py`.
  Manter fila, prazos e validação integral. Eventos de progresso não contam como geração
  nem podem mudar a agregação da rota JSON.
- Usar rota síncrona curta com autorização de `research_user`, resposta tipada em `schemas.py`
  e leitura por titular e chave em `repository.py`. Verificar tipo, idade e conversa, admitindo
  tentativa nova ainda sem conversa. Não reutilizar o caminho de reserva do POST nem a escrita
  de timeout do replay. Sem migração ou retenção de eventos. A consulta recupera o resultado
  mesmo depois que a fila desaparece e evita iniciar uma geração se o envio nunca chegou.
- Em `frontend/src/features/research/`, adaptar `sse.ts`, `api.ts` e `AssistantPage.tsx`.
  Isolar a espera cancelável e a validação das respostas. Reaproveitar o estado de espera
  existente e conferir design e acessibilidade antes de mudar a tela.
- Registrar no servidor somente identificador de solicitação, operação, resultado
  (`accepted`, `pending`, `recovered`, `failed`) e código seguro quando aplicável.
  `recovered` significa resposta 200 da consulta. Sem inferir que o navegador a exibiu.
- Riscos a verificar em integração: buffering do proxy, corrida entre salvamento e consulta,
  limite do relógio durante a leitura, versão anterior sem a rota GET e respostas tardias.
  Uma API anterior ainda conclui o envio normal. Na ausência da consulta, manter saída manual.
  Não exigir implantação de Stage para comprovar os cenários locais.
