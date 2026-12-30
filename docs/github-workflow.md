# Fluxo integrado do GitHub

## Da tarefa à entrega

```mermaid
flowchart LR
  I[Issue e aceite] --> B[Branch vinculada e commits Refs]
  B --> R[PR: Closes e spec]
  R --> C[CI: backend, frontend e automações]
  C --> D[Merge em develop]
  D --> F[Issue fechada; Project opcional]
  D --> S[PR develop para stage]
  S --> H[Health da API e Pages]
  H --> T[Tag vMAJOR.MINOR.PATCH]
  T --> Q[Gates de qualidade e publicação]
  Q --> G[GHCR e release com digests]
```

Após concluir a migração da spec 0019, `develop` será a branch padrão e a base das tarefas. Até que a PR seja integrada e as configurações externas sejam aplicadas, a branch padrão e os settings do GitHub ainda podem apontar para `main`; consulte o progresso da spec antes de executar uma release. `stage` valida candidatas e tem implantação externa em Render, Supabase e Cloudflare Pages pela spec 0018. Com o fluxo novo ativo, uma tag `vMAJOR.MINOR.PATCH` no SHA da ponta atual de `stage` publica imagens e release no GHCR; não há implantação de produção. A spec descreve o comportamento; a Issue identifica a
tarefa e, se configurado, o Project organiza prioridade, responsáveis e progresso. Nenhum desses
registros substitui as evidências de verificação.

## Iniciar uma tarefa

1. Abra uma Issue pelo formulário **Tarefa**, com resultado esperado e aceite.
2. Se o Project estiver configurado, defina prioridade P0–P3 e ordem. Atribuir responsável
   move a Issue para **In progress** somente após sincronização comprovada. Quando a
   spec fica `pronta` na branch da feature e é publicada, a Issue sem responsável vai
   para **Ready** (spec 0014); por isso, marque a spec `pronta` antes de atribuir.
3. Crie a spec quando aplicável e uma branch ligada à Issue:

   ```powershell
   gh issue develop 123 --base develop --name feature/0007-issue-123-descricao
   git fetch origin
   git worktree add .worktrees/feature-0007-issue-123-descricao --track -b feature/0007-issue-123-descricao origin/feature/0007-issue-123-descricao
   ```

4. Commits seguem Conventional Commits e incluem `Refs #123` no corpo:

   ```powershell
   git commit -m 'feat(backend): adiciona recurso' -m 'Refs #123'
   ```

   A autoria é sempre humana: commits, PRs, issues e comentários não incluem
   `Co-Authored-By` de agentes de IA (Claude, Cursor, Codex, OpenCode, Copilot
   etc.) nem rodapés como "Generated with ...". Ver `.agents/rules/git.md`.

5. Abra uma PR para develop, com **uma linha real** `Closes #123`, o caminho da
   spec e evidências. Branches aceitas: `feature|fix|chore|docs/`, número de spec
   opcional, `issue-123-descricao`. A referência deve ser uma Issue local aberta.
   Commits de merge usados para atualizar a branch são dispensados do rodapé.
6. Aguarde CI. Quando houver outra pessoa com permissão de escrita disponível,
   solicite revisão independente. Resolva conversas e atualize a branch se `develop`
   avançar. Faça merge pelo GitHub.

Promoções e sincronizações reversas aceitam develop ↔ stage do mesmo repositório. Esses dois
fluxos dispensam Issue nova e rodapés dos commits históricos. Use **merge commit** nas
promoções para preservar a ancestralidade entre branches duradouras. Uma correção
de release volta ao fluxo de tarefa em develop. Após uma promoção, abra as PRs
reversas necessárias para a origem conter o commit atual da base antes da próxima
promoção. Elas exigem os mesmos checks; não faça push direto. Isso
evita que a exigência de branch atualizada impeça a próxima release. Não há merge automático.

Quando não há divergência — `stage` já contém `develop`, ou seja, o segundo número de
`git rev-list --left-right --count origin/develop...origin/stage` é `0` — a sincronização
reversa é a PR direta da própria branch `stage`. A política de PR (`.github/scripts/policy.cjs`)
só dispensa Issue, `Closes` e rodapés para o par literal `stage` → `develop` (e
`develop` → `stage`); uma branch auxiliar como `chore/sync-*` cai na regra de naming e
exige Issue aberta, uma linha `Closes #N` no corpo da PR e `Refs #N` em cada commit.
Não apague a branch de origem no merge:

```powershell
gh pr create --base develop --head stage --title 'chore(release): sincroniza stage com develop' --body-file corpo.md
gh pr merge --merge --delete-branch=false
```

Esse caminho não move conteúdo: ele devolve apenas o merge commit da promoção, como
fez a PR #112 (zero mudança de arquivos, árvores idênticas).

Se uma nova feature entrar em develop antes de uma promoção ou sincronização terminar,
deixando `stage` atrás da base, use este procedimento de recuperação, sempre em uma
branch temporária e com merge commit:

```powershell
gh issue develop 123 --base develop --name chore/issue-123-sync-stage
git fetch origin
git worktree add .worktrees/chore-issue-123-sync-stage --track -b chore/issue-123-sync-stage origin/chore/issue-123-sync-stage
git -C .worktrees/chore-issue-123-sync-stage merge --no-ff origin/stage
git -C .worktrees/chore-issue-123-sync-stage push origin HEAD
gh pr create --base develop --head chore/issue-123-sync-stage --title 'chore(ci): sincroniza stage com develop' --body 'Closes #123'
```

Depois do merge dessa PR, repita develop → stage. Para divergência de stage, incorpore também `origin/stage` na branch temporária antes de abrir a PR para develop.
Esse procedimento promove o develop atual, incluindo features novas; se a release
precisar ser congelada, crie uma decisão explícita de produto antes de prosseguir.

## O que roda automaticamente

| Workflow | Evento | Resultado e permissões |
|---|---|---|
| CI | PR aberta, atualizada, reaberta, editada ou pronta para revisão; push em develop/stage | Quality + política de PR + política de commits (Conventional Commits e autoria humana no range do PR) + Secrets (gitleaks só nos commits do evento); token de leitura; sem secrets |
| Quality | Chamado por CI e Release | Python 3.13/uv locked, Ruff, pytest com PostgreSQL 17, complexidade ciclomática do backend contra `.complexity-baseline.json` (testes do script e relatório); Node 22/npm ci/lint/test/`build:check` (build com checagens de catálogo e fontes); testes Node (incluindo o núcleo do harness), checagem de projeções, diagnóstico do harness e actionlint |
| Project sync | Issue aberta/reaberta/fechada/atribuída/desatribuída; ciclo de draft/revisão/fechamento de PR; push em `feature/**` que altera `specs/*/spec.md` | Adiciona item e atualiza Status, com PROJECT_TOKEN |
| Release | Push de tag `v*`; execução manual em `stage` para tag existente | Valida tag, SHA de stage, health, Quality; publica as imagens e cria release |
| Validate Mercado Livre Stage | Execução manual em `develop` (`workflow_dispatch`) | Usa environment `stage-validation` e secrets para executar a sonda OAuth/API existente contra o banco Stage; somente leitura para anúncios e não altera o gate |
| Stage monitoring worker | `:17` e `:47` UTC pelo agendador selecionado, ou disparo manual de `develop` | Environment `stage-validation`. Faz checkout de `stage`, roda um ciclo único (`--once`) com token de leitura e grava o heartbeat no banco Stage. Envia ping ao Healthchecks.io se configurado. A flag `STAGE_MERCADOLIVRE_THIRD_PARTY_VALIDATED` tem padrão `false` |
| Stage operational alerts | `:02` e `:32` UTC pelo agendador selecionado, ou disparo manual de `develop` | Environment `stage-validation` com `issues: write`. Sonda o health público com diagnóstico por tentativa, roda a checagem de prontidão com o código de `stage` e abre, comenta ou fecha a Issue com rótulo `ops-alert` |

O check obrigatório chama-se **CI**. Ele falha se qualquer gate falhar ou for
cancelado. Não usamos filtros de caminhos que deixariam checks obrigatórios
pendentes. A política de PR é repetida quando o corpo é editado. A Issue deve
permanecer aberta até o merge; mudança externa da Issue após CI pode exigir rerun.
Como o check é avaliado pelo nome no SHA da head, um run antigo de `push` com `CI`
falho no mesmo SHA de uma PR mantém o merge bloqueado mesmo com o run da PR verde;
reexecute os jobs falhos com `gh run rerun <run-id> --failed` (observado na PR #112).

O fechamento é nativo do GitHub: `Closes #123` só fecha ao integrar na branch
padrão. Alterar a padrão para outra branch adia esse fechamento e a ativação dos eventos
de Issues até que os workflows cheguem à branch padrão. Fechar a Issue não significa que
a feature já foi implantada: significa que foi integrada na linha diária.

**Validação operacional do Mercado Livre:** após integrar o workflow
`validate-mercadolivre-stage.yml` em `develop`, crie o environment GitHub
`stage-validation`, restrinja-o a deployments do branch `develop` e cadastre como
secrets `STAGE_DATABASE_URL`, `STAGE_MERCADOLIVRE_OAUTH_KEY`,
`STAGE_MERCADOLIVRE_CLIENT_ID` e `STAGE_MERCADOLIVRE_CLIENT_SECRET`. Copie os
valores correspondentes do serviço API no Render; nunca os coloque em workflow,
Issue, PR, `.env` versionado ou artefato. O workflow recebe os IDs MLB de teste
como inputs, fixa `MERCADOLIVRE_THIRD_PARTY_VALIDATED=false` e só injeta secrets
no passo que executa a sonda. A sonda pode renovar e persistir o refresh token no
PostgreSQL do Stage (refresh tokens são de uso único); não cria nem altera
produtos. Consulte [a operação da integração](apps/infraestrutura.md#sonda-oficial-do-mercado-livre-no-github-actions)
para escolher IDs permitidos, conferir o relatório e limpar os secrets quando a
validação terminar. O workflow nunca ativa o gate.

Os workflows de prontidão da spec 0067 só aceitam jobs a partir de `develop` e serializam as
execuções de cada workflow. `STAGE_OPS_SCHEDULES_ENABLED=false` pausa os dois, inclusive o
disparo manual. A Issue `ops-alert` abre na primeira falha, recebe comentário quando o conjunto
de sinais muda e fecha na recuperação. Falhas do próprio workflow aparecem no GitHub Actions.

A sonda ajustada pela spec 0094 roda a partir de `develop` e tolera HTTP 429 temporário no mesmo
ciclo. O alerta recebe o resultado final da sonda. Após integrar a mudança, confira na primeira
execução automática de Stage o passo **Sondar o health público** e o resultado da checagem de
prontidão. Detalhes no [runbook da sonda](apps/infraestrutura.md#sonda-http-da-api-de-stage--spec-0094).

A spec 0093 acrescenta `workflow_dispatch` com `source=cloudflare` para o agendador externo.
Durante a transição, `STAGE_OPS_SCHEDULER=cloudflare` habilita os jobs de origem externa e
faz os jobs do cron nativo pularem. Sem essa configuração, o cron nativo continua sendo o
padrão. O worker confirma no Healthchecks.io somente depois de gravar o heartbeat com
sucesso, com o segredo `STAGE_WORKER_HEALTHCHECKS_PING_URL` do environment
`stage-validation`. A ativação externa em Stage ainda está pendente. Veja a sequência e
a reversão no [runbook](apps/infraestrutura.md#prontidão-e-alertas-operacionais--spec-0067).

## Proteções e ativação inicial

Administrador do repositório:

```powershell
gh repo edit SamiaLuvanice/bestprice --default-branch develop
.\scripts\configure-github.ps1          # inspecionar JSON
.\scripts\configure-github.ps1 -Apply   # criar/atualizar ruleset integration-branches
```

O ruleset exige em `develop` e `stage` PR, conversas resolvidas e **CI** atual
em relação à base. A aprovação humana é opcional para permitir o trabalho solo;
quando houver outra pessoa disponível, solicite revisão independente. Proíbe
remoção e force push; não configura bypass de administrador.
O script preserva outros rulesets. Um administrador precisa autorizar Actions e
as Actions fixadas nos YAMLs se houver uma allowlist da organização.

**Bootstrap:** o CI da PR pode rodar antes do merge dos workflows. Ative a proteção
após confirmar o primeiro check CI, ainda antes de integrar a PR inicial. Templates, eventos de Issues e workflow_dispatch ficam disponíveis quando os arquivos entram
na branch padrão. O workflow de release então aceita tags SemVer; o dispatch de recuperação
usa `stage` e uma tag existente. Não copie workflows isolados diretamente para branches
protegidas nem use bypass para instalar o próprio fluxo.

O ruleset mantém aprovação mínima zero e não exige aprovação após o último push.
Essa configuração permite que a única pessoa do projeto integre PRs depois do CI.
Para exigir revisão humana no futuro, atualize o ruleset e este script juntos.

## Configurar o Project (permissão adicional)

O `GITHUB_TOKEN` não acessa Projects; a automação usa um PAT dedicado. Neste
repositório, `PROJECT_TOKEN`, `PROJECT_OWNER` e `PROJECT_NUMBER` já estão
configurados (conferido em 11/10/2026). Os passos abaixo valem para recriar a
configuração; nenhum token de sessão é copiado para Actions.

1. Para configurar interativamente pela CLI: `gh auth refresh -s project` e complete
   a autorização no navegador. Crie um Project pelo GitHub ou
   `gh project create --owner SamiaLuvanice --title bestprice --format json`.
   Guarde seu número, associe o repositório pela interface ou `gh project link`.
2. O campo **Status** usa as opções existentes **Backlog**, **Ready**, **In progress**,
   **In review**, **Develop**, **Stage** e **Released**. `Released` preserva os itens que estavam em `Main` quando a opção foi renomeada; eventos futuros do sync não atribuem esse estado. A sincronização não cria opções;
   `Ready` é definido pela spec da branch da feature (ver abaixo), e um `Ready`
   manual é sobrescrito no próximo evento sincronizado. Crie **Priority** com P0/P1/P2/P3
   e uma visão Board por Status.
   Priorização e ordenação são manuais. Desative automações nativas que também
   alterem Status (especialmente fechamento/merge), evitando disputa com este workflow.
3. Para um Project de usuário, crie um PAT dedicado com expiração e escopo `project`
   e acesso de leitura ao repositório (`public_repo` para este repositório público;
   `repo` se for privado). O titular precisa poder escrever no Project. Nunca use
   esse token para executar código de PR ou como credencial de publicação.
4. Configure o secret usando o prompt seguro de `gh secret set PROJECT_TOKEN`;
   defina `gh variable set PROJECT_OWNER --body SamiaLuvanice` e
   `gh variable set PROJECT_NUMBER --body NUMERO`. Pode usar a interface Settings
   → Secrets and variables → Actions. Não coloque valores secretos na documentação.
5. Após os workflows estarem na padrão, reconcilie itens anteriores:

   ```powershell
   gh workflow run project.yml --ref develop -f kind=issue -f number=12
   # Para uma PR: -f kind=pr -f number=NUMERO
   ```

| Item | Estado no GitHub | Status no Project |
|---|---|---|
| Issue | Aberta sem responsável, com spec `pronta` em uma branch da feature | Ready |
| Issue | Aberta sem responsável, sem branch/spec ou com spec em outro status | Backlog |
| Issue | Aberta com responsável | In progress |
| Issue | Fechada pelo `Closes #...` após merge em develop | Develop |
| Issue | Fechada como não planejada | Backlog (não há opção Canceled) |
| PR | Draft aberto | In progress |
| PR | Aberta pronta para revisão | In review |
| PR | Merge em develop | Develop |
| PR | Merge em stage | Stage |
| Issue/PR | Status `Main` antes da migração | `Released` após renomear a opção no Project |
| PR | Fechada sem merge | Backlog |

**Ready pela spec (0014).** A branch `feature/<spec>-issue-<n>-<slug>` liga a Issue
`#n` à pasta `specs/<spec>-*`. O status vem do campo `status:` do cabeçalho de
`spec.md`, lido pela API no SHA atual da branch quando a execução começa; como as
execuções da mesma Issue são serializadas (ver abaixo), a última reflete o estado
mais recente. A Issue aberta sem responsável vai a **Ready** se ao menos uma de suas
branches tiver a spec `pronta`; responsável continua levando a **In progress** e
Issue fechada ignora a spec. O push só conta quando altera a spec da própria branch
(atualizar com `develop` não conta). Branch sem a pasta da spec é o estado normal do
início e fica em Backlog sem aviso; pasta ambígua, cabeçalho ausente ou status fora
de `rascunho|pronta|implementada|descartada` geram aviso no resumo, sem falhar.
Branches fora desse padrão (`fix/`, `docs/`, `feature/` sem número de spec) e a linha
`Issue:` da spec não participam. Remover a branch não dispara sincronização; o
Status é recalculado no próximo evento da Issue ou pela reconciliação manual.
Force-push conta como alteração da spec. Pushes e eventos da mesma Issue usam o
mesmo grupo de concorrência (o número da Issue), então não gravam fora de ordem.

O gatilho `push` disponibiliza `PROJECT_TOKEN` em execuções de branches de feature.
Os scripts continuam vindo da branch padrão e a spec é lida como dado, mas o YAML do
workflow vem da branch publicada; só colaboradores com escrita publicam branches, e
forks não disparam `push` aqui. O gatilho só existe em branches que já contêm o
workflow atualizado.

Issues e PRs aparecem como itens separados. O status de uma PR mergeada vem de sua
`base.ref`, e bases diferentes de `develop` ou `stage` causam erro explícito
antes de alterar o Project. Para uma Issue fechada, a reconciliação consulta os
`ClosedEvent` da timeline GraphQL e o campo `closer`, que identifica diretamente a PR
que causou cada fechamento. O fechamento atual é o `ClosedEvent` mais recente; ele só
é aceito se estiver a até 60 s do `closed_at` da Issue, porque o GitHub grava os dois
separadamente e eles podem diferir em alguns segundos (na Issue #33, 1 s). A
reconciliação usa `Develop` somente quando esse evento tem uma PR mergeada (`mergedAt` preenchido) em
`develop`. Não se exige igualdade dos horários do merge e do evento de fechamento, que
a API não garante. Assim, outras PRs vinculadas ou merges antigos não são confundidos
com a causa do fechamento: uma Issue reaberta e fechada manualmente não herda a PR de
um fechamento anterior. Se o GitHub não retornar uma PR causal correspondente, a Issue
fechada volta para `Backlog`, sem inferir `Released` ou atribuir um fechamento manual a
uma PR antiga. Referência: [tipo
ClosedEvent na API GraphQL](https://docs.github.com/en/graphql/reference/issues#closedevent).

Uma Issue fechada como não planejada volta a `Backlog`; o resumo da execução informa
que o Project não tem opção `Canceled`. A API adiciona itens de forma idempotente,
consulta o estado atual e preserva prioridade/ordenação. Eventos são serializados
por número. Workflow sem token gera aviso e resumo **não sincronizado**; erro de
token/campo com token presente falha visivelmente. Corrija a configuração e execute
novamente. Eventos criados por outro workflow usando GITHUB_TOKEN podem não gerar
novo workflow; reconcilie explicitamente esses casos. Não há sincronização
retroativa automática.

## Entrega e implantação

Com a migração ativa, cada push de tag `vMAJOR.MINOR.PATCH` dispara Release. Antes de criar a tag, confirme no painel Render que o deploy Live corresponde à ponta atual de `stage` e valide API e Pages. O workflow exige que a tag esteja no SHA exato dessa ponta, valida health e executa Quality; os jobs
publicam `ghcr.io/samialuvanice/bestprice-backend` e `bestprice-frontend` com tags
SemVer e `sha-SHA_COMPLETO`. Tags `build-*` identificam imagens e não criam releases. A release só é criada quando as duas imagens terminam e contém seus **digests**. SBOM e provenance são gerados
pelo BuildKit. São imagens Linux amd64; frontend servido por nginx.

Para recuperar uma execução de release, dispare manualmente na branch `stage` para uma tag existente:

```powershell
gh workflow run release.yml --ref stage -f version=v1.0.0
```

Versões existentes não são sobrescritas. O job `prepare` valida a tag preexistente e o SHA testado,
o job final a consulta novamente antes de criar a release e o ruleset `delivery-tags`
impede apagar ou mover tags `v*`/`build-*`. Se a tag mudar entre a consulta final e
o POST da release, o GitHub pode ainda rejeitar a operação; a release deve então ser
considerada falha e a tag precisa ser investigada por um administrador.
Tags de imagem são conveniências mutáveis;
use `imagem@sha256:...` da release para entrega/rollback reproduzível. Se só uma
imagem foi publicada, não há release concluída: corrija a falha e rerode todos os
jobs para o mesmo commit/versão. Uma falha parcial pode deixar imagens sem release.
Após uma release completa, escolha uma nova versão para outra entrega. Não existe
tag `latest` nem rollback automático. Execuções pendentes podem ser agrupadas pelo
controle de concorrência; se for necessário entregar um commit intermediário,
prepare uma promoção/release explicitamente.

GHCR usa `GITHUB_TOKEN` com `packages: write`; criação da release usa `contents:
write` somente no job final. Pacotes novos podem ser privados mesmo em repositório
público: ajuste a visibilidade e o acesso do repositório nas configurações do pacote.
Se um pacote já existe, permita acesso de Actions deste repositório. Consumidores
de pacote privado precisam de credencial própria com `read:packages`.

**Implantação externa de stage:** a [spec 0018](../specs/0018-backend-stage-render-supabase/spec.md)
configura Render, Supabase e Cloudflare Pages fora do workflow Release. As PRs
[#68](https://github.com/SamiaLuvanice/bestprice/pull/68) e
[#69](https://github.com/SamiaLuvanice/bestprice/pull/69) integraram a migration
RLS e promoveram a revisão `0b5aea4` para `stage`. O CI da revisão terminou às
16:42:07 UTC; o Render iniciou o deploy automático às 16:42:09 UTC, aplicou
`20261014rls` e ficou Live. Pages publicou a mesma revisão; health direto e pelo
proxy retornaram 200 com banco `ok`. Uma pausa controlada do Supabase produziu
503 seguro na API e evento de health check 503 no Render, seguido de 502 na
borda; o restore recuperou o health 200. O controle de rollback do Render foi
exercitado com um deploy anterior do mesmo commit #67, antes da migration;
reversão entre versões e rollback Pages não foram testados. O procedimento e os
limites estão na [verificação 0018](../specs/0018-backend-stage-render-supabase/verification.md).
A entrega por tag termina em GHCR e release; produção continua
sem destino de implantação. Não reutilize credenciais de estudo em infraestrutura
pública.

## Evidências visuais

Capturas de verificação e revisão (antes/depois, telas prontas, comparação com o Figma) não entram
no repositório: o Git guarda binários no histórico para sempre, e cada spec visual aumentaria de vez
o clone, as worktrees e o checkout do CI (spec 0071).

1. Arraste as imagens para a descrição do PR ou para um comentário. O GitHub hospeda o arquivo e
   gera um link `https://github.com/user-attachments/...`.
2. Em `specs/<id>/verification.md`, registre o que cada imagem comprova e o link do anexo, ou o nó
   e a versão salva do Figma (`?node-id=...` e o nome da versão no histórico do arquivo).
3. Referências e inspirações entram como link para a origem, nunca como cópia.

Só ficam no repositório imagens que precisam durar com o código (por exemplo, um diagrama citado
na documentação) e as referências dos testes visuais. A regra, os formatos e o limite de 500 KB
estão em `.agents/rules/evidencia.md`. O hook `image-budget` do pre-commit e o passo "Imagens
dentro do limite" do CI recusam imagem acima do limite fora de `images.exempt` (`harness.yaml`) e,
pelo mesmo script, outros binários acima do limite de `binaries` (spec 0074);
para reduzir uma imagem, use `node frontend/scripts/optimize-images.mjs <arquivo>` (exige
`npm ci` em `frontend/`). O padrão é largura máxima de 1600 px e qualidade 80; captura de página
inteira costuma precisar de `--max-width 1000 --quality 60`. Rode o modo com perda uma vez, sobre o
original; assets do produto e da marca só recebem `--lossless`.
`node .agents/scripts/image-budget.mjs --report` mede o total versionado.

O repositório é público, e anexos de PR também: qualquer pessoa com o link abre a imagem, e ela
não se apaga de forma prática. Nunca anexe nem versione captura com dados pessoais de usuários
reais, tokens, cookies ou cabeçalhos de autenticação, `.env`, consoles de provedor (Render,
Supabase, Cloudflare) ou URLs internas do Stage. Use dados fictícios ou de seed e recorte ou borre
o que sobrar antes de anexar.

## Manutenção e referências

Actions estão fixadas em commits. Revise atualizações periodicamente; o actionlint
também tem versão fixa. Mantenha o nome do check CI estável ou atualize o ruleset
junto. Specs/verification e a aba Actions guardam evidências; resultados pytest e
metadados de imagens ficam disponíveis por sete dias.

- [Vínculo e fechamento de Issues](https://docs.github.com/en/issues/tracking-your-work-with-issues/using-issues/linking-a-pull-request-to-an-issue).
- [Projects via Actions e permissões](https://docs.github.com/en/issues/planning-and-tracking-with-projects/automating-your-project/automating-projects-using-actions).
- [Eventos, branch padrão e pull_request_target](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows).
- [Publicação de imagens](https://docs.github.com/en/actions/tutorials/publish-packages/publish-docker-images).
- [GHCR e acesso aos pacotes](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry).
