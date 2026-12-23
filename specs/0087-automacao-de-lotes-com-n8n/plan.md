# Plano 0087 — execução dos lotes com n8n

[Spec](spec.md) · [Tarefas](tasks.md) · [#463](https://github.com/SamiaLuvanice/bestprice/issues/463)

## Contrato

As duas rotas usam a credencial de serviço, o limite de 30 pedidos por minuto
(compartilhado com `/batches`), a ordem de recusa e o erro plano da
[0086](../0086-ingestao-lotes-ofertas/plan.md).

`POST /api/internal/discovery/v1/executions` inicia, acompanha ou retoma:

```json
{"version": 1, "source": "synthetic", "window": "2026-12-23T17:00:00Z"}
```

| Situação da chave `(source, window)` | Resposta |
| --- | --- |
| Nova, falha anterior ou interrompida | `202`, `running`; o processamento começa ou recomeça |
| Em andamento | `202`, `running`, sem novo processamento |
| Terminada (`succeeded` ou `partial`) | `200` com o resultado guardado |
| Falhou por conflito de conteúdo | `409 run_conflict` |
| Janela que não é hora cheia, > 5 min no futuro ou além da retenção | `422 invalid_field`, `window` |

`GET /api/internal/discovery/v1/executions/{execution_id}` devolve `200` com o mesmo
corpo, ou `404 not_found`. Só lê: não retoma nada.

```json
{"version": 1, "source": "synthetic", "execution_id": "synthetic-20261223T170000Z",
 "window": "2026-12-23T17:00:00Z", "status": "partial", "attempt": 1,
 "started_at": "2026-12-23T17:00:01Z", "finished_at": "2026-12-23T17:00:01Z",
 "batches_total": 2,
 "batches": [{"run_id": "synthetic-20261223T170000Z-1", "counts": {"first": 3}}],
 "counts": {"first": 3}, "error": null}
```

`status`: `running`, `succeeded`, `partial` ou `failed`. `error`: `source_unavailable`,
`run_conflict`, `interrupted`, `internal_error` ou nulo. `partial` é qualquer motivo de recusa do contrato;
`duplicate` e `stale` são redundância, não recusa. O `execution_id` é o identificador de
correlação: aparece no n8n, nos `run_id` dos lotes e no log da API.

## Backend

- **Tabela `discovery_executions`**: chave única `(source, window_start)`, estado, tentativa, prazo (`lease_expires_at`), início, fim, lotes (JSONB) e erro. RLS como as demais; sem FK para o domínio pessoal. Migration `20261223discoveryexec`.
- **Processamento** em tarefa de fundo da própria API, um lote por transação pelo `receive_batch` da 0086. Cada tentativa reenvia todos os lotes: os já gravados devolvem o resultado original.
- **Queda no meio**: o prazo de 60 s é renovado a cada lote. Vencido, a leitura mostra `failed`/`interrupted`, e o próximo POST retoma. O número da tentativa impede que um processamento antigo escreva sobre o novo.
- **Fonte sintética**: lê `batch-*.json` de `DISCOVERY_SYNTHETIC_DIR` (o Compose monta os exemplos da 0084, somente leitura). Desloca todos os instantes para que a última observação caia no início da execução, guardado na primeira tentativa. O conteúdo é o mesmo em toda retomada, o que preserva a idempotência.

## n8n

`automation/n8n/descoberta-ofertas.workflow.json`, com o README de operação ao lado.

```text
Manual ─ Parâmetros ┐
Agenda ─────────────┴ Definir janela ─ Estado ─ Consultar? ─┬ POST iniciar ─┐
                                         ▲                  └ GET consultar ┴ Avaliar ─ Decidir ─┬ total
                                         └──────────────── Aguardar ◄──────────────── continuar ─┼ parcial
                                                                                                 └ erro
```

Um único nó de código, `Avaliar resposta`, decide repetir, concluir ou parar. Sem
nó de banco. Redirecionamentos não são seguidos, para a credencial não sair do backend.
Imagem fixada em `2.49.9`, canal `stable` em 23/12/2026.

No Compose, o serviço `n8n` só sobe com o perfil `n8n`, publica em `127.0.0.1`, guarda
dados em volume próprio e fica em uma rede compartilhada só com o backend. A verificação mostrou
que isso não barra o acesso por IP, já que a porta do banco é publicada na máquina: a proteção
efetiva é não dar ao n8n a credencial do banco. A URL vem de
`BESTPRICE_API_URL`. Isso exige liberar `$env` nas expressões; o ambiente do contêiner não
guarda segredo (a chave de cifra fica no volume). Execuções são apagadas após 7 dias.

## Decisões e alternativas

1. **Execução no FastAPI, não lotes montados no n8n.** A Issue delega a fonte ao FastAPI, e a #469 troca só a fonte. Descartado: o n8n ler os JSON e chamar `/batches`.
2. **Assíncrono com prazo, não resposta síncrona.** A fonte real pode demorar mais que uma requisição. Descartado: fila ou worker próprio, desnecessário para dois lotes por hora.
3. **Chave por hora cheia, validada no backend.** Garante que manual e agenda gerem a mesma chave. Cara de reverter: mudar a cadência para menos de uma hora muda a regra.

## Arquivos

Backend: `discovery/executions.py`, `discovery/synthetic.py`, migration; alterados `models`,
`repository`, `routes`, `schemas`, `settings`, `errors`. Testes: `test_discovery_executions_integration.py`,
`test_discovery_executions_http.py`, `test_discovery_synthetic.py`. Automação: `automation/n8n/`,
`.github/scripts/n8n-workflow.test.cjs`. Infra: `docker-compose.yml`, `scripts/compose-worktree.ps1`.

## Riscos

- Tarefa de fundo morre com o processo: coberto pelo prazo e pela retomada.
- O teste do JavaScript não prova o fluxo; a prova é a execução no n8n, em `verification.md`.
- O limite de pedidos é compartilhado. Consultar a cada 5 s gasta 12 por minuto.
