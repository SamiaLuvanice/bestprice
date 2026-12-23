# Verificação da spec 0087

[Spec](spec.md) · [Plano](plan.md) · [#463](https://github.com/SamiaLuvanice/bestprice/issues/463)

Execução em 23/12/2026, Windows 11, Docker 29.1.3, n8n **2.49.9**
(`sha256:ad0b4e4601b7…`), PostgreSQL 17. Compose isolado da worktree, com credencial gerada para o
teste. Horários em UTC. Nenhum serviço pago, fonte real ou ambiente compartilhado foi usado.

## Integração

O [PR #490](https://github.com/SamiaLuvanice/bestprice/pull/490) foi integrado em `develop` no commit `a521298`, com o CI verde, e fechou a
[issue #463](https://github.com/SamiaLuvanice/bestprice/issues/463). O
[CI pós-merge](https://github.com/SamiaLuvanice/bestprice/actions/runs/51407664305) passou. A spec passou a `implementada` na
[issue #491](https://github.com/SamiaLuvanice/bestprice/issues/491).

## Portões

| Portão | Resultado |
| --- | --- |
| `backend:lint`, `backend:complexity` | ok; nenhum bloco C ou pior no diff |
| `backend:test` | 1017 aprovados, 4 pulados, 0 falhas, com PostgreSQL real. Mesmo comando do portão, dividido em 5 partes paralelas, cada uma com seu banco |
| `frontend:*` | ok; 70 arquivos, 1017 testes (o frontend não mudou) |
| `automation:*` | ok; 125 testes, 8 deles do fluxo |

Os 4 pulados são o mesmo número registrado na 0086. Dois são testes de script POSIX; os outros dois não foram identificados.

## Critérios, no n8n real

| AC | Observado |
| --- | --- |
| AC01 | Importado por `n8n import:workflow` em duas instâncias novas, inativo. Em base limpa, manual às 18:03:32 terminou em `Sucesso parcial`; os dois lotes têm as contagens de `result-1.json` e `result-2.json`; 4 ofertas e 4 observações. |
| AC02 | Disparo da agenda às 18:00:00.069. Manual às 18:00:18 na mesma janela devolveu a mesma execução; o conteúdo das 5 tabelas ficou idêntico e não há observação repetida. |
| AC03 | Testes com 8 pedidos simultâneos, na criação e na retomada: só um processa. Janelas inválidas: 422 sem efeito. |
| AC04 | Servidor de respostas controladas: 401, 403, 409, `disabled` e 307 com HTML receberam **uma** chamada cada e o fluxo terminou em erro. O destino do redirecionamento não foi chamado. |
| AC05 | API real em 429: esperou os 57 s do `Retry-After` e concluiu. Controlado: 7 s do cabeçalho, 10 s sem ele, 20 s após conexão derrubada, depois sucesso total. 503 contínuo: 5, 10, 20, 40, 60 s e parada em `tentativas_esgotadas` na sexta chamada. O limite de 10 min foi provado só pelo teste do nó. |
| AC06 | `partial` termina em `Sucesso parcial` e `succeeded` em `Sucesso total`, ambos vistos no n8n. |
| AC07 | `docker kill` na API com o lote 1 gravado e o 2 em curso. O n8n repetiu, a execução constou como interrompida 60 s após o início, e a tentativa 2 terminou às 18:05:04 com as contagens do contrato: 1 execução, 2 lotes, 4 ofertas, 4 observações. |
| AC08 | Cópia de teste com agenda por minuto: 1 disparo publicada; nenhum em 130 s depois de retirar a publicação. O worker seguiu registrando ciclos a cada 15 s (18:02:58, 18:03:13). |
| AC09 | Busca pelo valor da credencial nos volumes das duas instâncias, nos logs do n8n e da API e no fluxo exportado: nenhuma ocorrência. Só nós genéricos, sem banco. |
| AC10 | Testes de ordem de recusa, migração (subida, descida, RLS, dados intactos) e retenção. |

## Preparo pela tela

Em instância e banco novos, no Chrome, às 18:23: conta, credencial restrita ao domínio `backend`,
importação do arquivo, execução manual com as contagens do contrato, **Publish**, **Unpublish** e
retomada da janela das 17:00 pelo nó de parâmetros. Tudo concluiu, sem resposta 4xx ou 5xx na API.

O percurso corrigiu o README: a credencial só é reconhecida ao abrir cada nó, o botão **Execute** vem
apontado para a agenda e o n8n anuncia sucesso também no resultado parcial. Não foi testado se a
restrição de domínio bloqueia outros destinos. O arquivo foi enviado pelo campo da página, não pela
janela de seleção do sistema.

## Achados que mudaram a entrega

- **Log invisível.** O Uvicorn não emite `INFO` de loggers fora da sua hierarquia. O registro por lote da 0086 nunca apareceu na API real, e o `caplog` escondia isso. Corrigido nos dois, com teste que falhou antes.
- **Isolamento de rede parcial.** O n8n não resolve `db` pelo nome, mas alcança o banco por IP, porque a porta é publicada. O texto do AC09 foi corrigido: a proteção é ele não ter a credencial.
- **Revisão independente** (`arch-reviewer`, sem bloqueadores). Faltavam testes para o lock e para a renovação do prazo: acrescentados, e remover cada proteção agora os derruba. Corrigidos: resposta que não é JSON, ID com NUL, erro inesperado preso em andamento e log de tentativa superada. Documentado: a retomada tardia encontra ofertas vencidas.

## Limites e pendências

- AC01: "nenhuma chamada externa" vem dos nós do fluxo, que só chamam o backend. O tráfego não foi capturado, e o próprio n8n pode contatar serviços dele.
- `N8N_PORT` não foi incluída no `.env.example`; o padrão está no Compose.
- Nada foi exercitado em Stage. A fonte real segue na #469.
