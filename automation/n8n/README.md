# Coleta de ofertas com n8n

O fluxo [`descoberta-ofertas.workflow.json`](descoberta-ofertas.workflow.json) pede ao BestPrice a
coleta de uma janela de uma hora, acompanha o andamento e trata as falhas. A consulta da fonte, os
preços e as gravações ficam na API. Hoje a única fonte é fictícia, e o piloto só roda localmente.
Desenho e contrato: [spec 0087](../../specs/0087-automacao-de-lotes-com-n8n/plan.md).

Versão testada: **n8n 2.49.9**, fixada no `docker-compose.yml`. Para atualizar, troque a versão,
importe o fluxo em uma instância nova e repita a verificação da spec.

## Preparar

1. Defina no `.env` local, sem versionar:

   ```text
   DISCOVERY_ENABLED=true
   DISCOVERY_SYNTHETIC_ENABLED=true
   DISCOVERY_SERVICE_TOKEN=<pelo menos 32 caracteres aleatórios>
   COMPOSE_PROFILES=n8n
   ```

2. Suba com `docker compose up -d --build`. Em uma worktree, use
   `.\scripts\compose-worktree.ps1 up -d --build`, que informa a porta do n8n.
3. Abra `http://localhost:5678` (ou `N8N_PORT`) e crie a conta local. Dispense o assistente de IA em **Set up later in Settings**.
4. Em **Overview › Credentials › Create credential**, escolha **Bearer Auth** e preencha:
   - nome (no título da janela): `BestPrice - descoberta`;
   - **Bearer Token**: o valor de `DISCOVERY_SERVICE_TOKEN`;
   - **Allowed HTTP Request Domains**: **Specific Domains**, com `backend`, para limitar o uso da credencial à API.
5. Crie um workflow. No menu `…` ao lado do nome, use **Import › From file** e selecione o JSON. Se o n8n oferecer conexão com ferramenta de IA, escolha **Skip**.
6. Os nós `Iniciar ou retomar` e `Consultar andamento` aparecem com um alerta de credencial. Abra e feche **cada um**: a credencial é reconhecida pelo nome e o alerta some. Se o campo **Bearer Auth** estiver vazio, selecione-a. O aviso `not accessible via UI` na URL é normal, porque a tela não lê a variável do contêiner.

O n8n salva sozinho. O fluxo chega sem publicação, então a agenda ainda não dispara.

## Executar e ler o resultado

Na seta ao lado de **Execute**, escolha **From Execução manual**: o botão vem apontado para a agenda. A janela é a hora cheia atual em UTC.
Repetir na mesma hora, à mão ou pela agenda, devolve a execução que já existe.

O n8n mostra "Workflow executed successfully" também no resultado parcial. Veja em qual destes nós o
fluxo terminou:

| Final do fluxo | Significado |
| --- | --- |
| `Sucesso total` | Todas as entradas aceitas ou já conhecidas |
| `Sucesso parcial` | Alguma entrada recusada. Veja `contagens` e `lotes` |
| `Parar com erro` | Nada mais será tentado. O motivo está na mensagem |

Os lotes fictícios têm recusas de propósito, então o final esperado é **parcial**. Na primeira
execução em um banco sem ofertas, as contagens são as de
[`result-1.json`](../../specs/0084-contrato-ofertas-lotes-sinteticos/examples/v1/result-1.json) e
[`result-2.json`](../../specs/0084-contrato-ofertas-lotes-sinteticos/examples/v1/result-2.json).
Nas horas seguintes o preço já é conhecido e os motivos mudam.

O nó `Avaliar resposta` mostra horários, contagens e o `execution_id`, que também está no log da API:
`docker compose logs backend`, procurando por `discovery execution`.

## Agendar, pausar e retomar

- **Agendar**: use **Publish**. Ele dispara no minuto zero de cada hora, no fuso `America/Sao_Paulo`. Mantenha uma só cópia publicada: o n8n é o único agendador da descoberta.
- **Pausar**: na seta ao lado de **Published**, use **Unpublish**. O monitoramento de preços não depende do n8n e continua.
- **Retomar uma janela que falhou**: preencha `janela` no nó `Parâmetros da retomada` (por exemplo `2026-12-23T17:00:00Z`), espere salvar e execute à mão. **Apague o valor depois**: ele fica salvo e valeria para as próximas execuções manuais. A agenda não passa por esse nó.
- **Retome logo.** Os lotes fictícios vencem entre 30 e 90 minutos após a primeira tentativa. Uma retomada tardia termina como parcial, mas com `expired` nas contagens e talvez nenhuma oferta gravada. Nesse caso, use a janela atual.
- Só são aceitas janelas dentro de `DISCOVERY_RETENTION_DAYS` (7 dias).

| Motivo do erro | O que fazer |
| --- | --- |
| `unauthenticated`, `forbidden` | Confira a credencial do n8n e o `DISCOVERY_SERVICE_TOKEN` |
| `disabled`, `synthetic_forbidden` | Confira `DISCOVERY_ENABLED`, `DISCOVERY_SYNTHETIC_ENABLED` e `APP_ENV` |
| `invalid_field` | A janela precisa ser uma hora cheia, em UTC, no formato do exemplo |
| `run_conflict` | Os lotes mudaram depois de parte ser gravada. Não repita a janela; use a próxima |
| `tentativas_esgotadas:…` | Cinco repetições falharam. Verifique a API e retome a janela |
| `http_…`, `resposta_inesperada` | Quem respondeu não foi a API. Confira `BESTPRICE_API_URL` |
| `tempo_maximo` | Passaram 10 minutos. A API pode ainda terminar; retome a janela para ver |

## Registros e segurança

- O n8n apaga os registros de execução após 7 dias. Para descartar antes, selecione-os em **Executions** e exclua. Isso não apaga ofertas nem execuções da API, que têm retenção própria.
- A credencial fica cifrada no volume `n8n-data`, junto com a chave de cifra. Remover o volume (`docker compose down -v`) apaga também o **banco local**. Se você ativou o serviço com `--profile n8n`, repita a opção no `down`.
- Não coloque segredo no ambiente do serviço `n8n`: as expressões do fluxo podem lê-lo.
- O n8n não recebe credencial do PostgreSQL e está em outra rede do Compose. Isso não é uma barreira completa: a porta do banco, publicada na máquina, continua alcançável por endereço.
- Ao exportar uma nova versão, deixe `janela` vazia e o fluxo sem publicação. Depois rode `node --test .github/scripts/n8n-workflow.test.cjs`, que recusa segredos, nós de banco e fluxo ativo.
