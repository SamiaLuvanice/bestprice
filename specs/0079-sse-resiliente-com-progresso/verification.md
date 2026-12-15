# Verificação da 0079

## 14/12/2026 — especificação e plano

- A [Issue #441](https://github.com/SamiaLuvanice/bestprice/issues/441) está vinculada à
  branch `feature/0079-issue-441-sse-resiliente-com-progresso`, criada de `origin/develop`
  em `e9db13b`. O plano fixa o contrato antes de distribuir trabalho de implementação.
- Revisão independente da spec sem bloqueios. Incorporados o caso de recomeço sem tempo
  disponível, a distinção entre conflito e tentativa pendente, a espera limitada e o anúncio
  de recuperação como exceção à 0069.
- QA documental do aceite e plano. Separados os erros 503 da consulta e da geração, definido
  prazo antes dos cabeçalhos e incluídas rejeições de identificador e conversa divergentes.
- `node .agents/scripts/gates.mjs --scope automation` passou com 117 testes, zero falhas e
  zero pulados. Harness e orçamento de imagens passaram. A primeira execução falhou por
  bloqueio de subprocessos no sandbox (EPERM). A repetição autorizada concluiu os três portões.
  O diagnóstico apontou as branches 0076 e 0079 com ponta já alcançável pela base. Na 0079,
  a verificação ocorreu antes do primeiro commit da spec.

## 14/12/2026 — implementação e verificação local

### Ciclos de comportamento

- T01. Em `backend`, os testes de stream e provedor falharam primeiro pela ausência de
  `progress`, depois pela ausência de `retrying_without_search`. Após as alterações,
  `python -m pytest -q tests/test_research_stream.py tests/test_research_provider.py -k "not real_postgres"`
  passou com 109 testes. A integração PostgreSQL é verificada à parte.
- T02. O teste de consulta recebeu 404 em vez de 202 antes da nova rota. A consulta pendente
  passou a devolver 202 e, aos 90 s, 504 sem encerrar a tentativa no banco.
- T03. A captura dos diagnósticos obteve zero dos quatro resultados antes da instrumentação.
- T04. Os testes da tela e do cliente falharam pela ausência de “Gerando resposta…” e por
  aceitarem identificador divergente. Após a correção, 74 testes focados passaram.
- T05. Fim prematuro sem aviso de recuperação, 202 sem consulta seguinte e falta de limite de
  30 s falharam antes da correção. Com o novo fluxo, 25 testes de `sendChat` e
  `AssistantPage.stream` passaram no ciclo inicial com relógio controlado.

### T06 — navegador, proxy, API e PostgreSQL

A partir da raiz da worktree com dependências instaladas, Chromium do Playwright e
`TEST_DATABASE_URL` apontando para um PostgreSQL local de teste com permissão de criar schema,
rode o comando abaixo. O teste usa as portas locais 5179 e 8079, duas sessões sintéticas e
um schema temporário exclusivo. Não usa credenciais reais de IA.

```powershell
backend/.venv/Scripts/python.exe specs/0079-sse-resiliente-com-progresso/qa/flow.py
```

No primeiro ensaio com Chromium, o fluxo normal passou e a resposta após a queda não apareceu
enquanto a rota de consulta ainda não existia. Com a rota implementada, os quatro envios passaram
usando React, proxy Vite, Uvicorn e PostgreSQL 18. A geração foi simulada e a verificação real
recebeu uma pausa para permitir observar o aviso. O teste interrompe a entrega do corpo ou
retém a resposta do servidor e simula a perda da conexão antes de entregá-la ao navegador.

| Momento da interrupção | Consultas do navegador | Resultado |
|---|---|---|
| Sem queda | Nenhuma | Gerando e verificando antes da resposta |
| Após salvar, entre delta e done | 200 | Resposta na conversa existente |
| Durante a geração | 202, depois 200 | Conversa nova aberta com a resposta |
| Antes dos cabeçalhos no navegador | 200 | Resposta recuperada pelo identificador original |

A recarga confirmou os pares de mensagens. O provedor registrou 4 gerações e o banco registrou
4 tentativas, 2 conversas, 8 mensagens e 4 usos na cota diária global. Após o parecer de QA,
repeti os quatro cenários com pesquisa habilitada. Os casos de interrupção durante a geração
e após salvar receberam fontes simuladas. O navegador confirmou, antes e depois da recarga,
o endereço da fonte, “Não verificado” e o texto das sugestões dentro do iframe. As duas outras
respostas continuaram sem fontes. O Uvicorn registrou accepted, pending e recovered sem conteúdo.

AC11 também foi exercitado com o cliente anterior. Em Node, transpilei os módulos de API,
SSE e utilitários de `e9db13b` com TypeScript e entreguei um fluxo simulado contendo os três
valores de progresso, reset, delta e done. A versão anterior ignorou o progresso, processou
reset e delta uma vez e retornou a resposta final original.

### Revisão independente e QA

A revisão encontrou três problemas que foram reproduzidos e corrigidos na mesma branch.

- O teste de reenvio com POST 200 JSON recebeu duas chaves diferentes. A resposta 2xx
  ilegível agora mantém a chave e não aciona consulta automática.
- Com uma fração de 0,75 ms e espera mínima de 100 s, o teste observou duas consultas em
  vez de uma. Agora o fim do orçamento encerra a espera mesmo com arredondamento do timer.
- O Uvicorn padrão não emitia os eventos INFO do módulo. A execução com
  `uvicorn.Config('app.main:app').load()` confirmou a ausência e depois a presença do registro.
  O diagnóstico do chat usa um logger filho do servidor sem elevar o nível de outras bibliotecas.

A revisão das correções terminou sem achados pendentes. QA independente executou 41 testes
focados e recomendou ampliar o cenário com fontes e a cobertura de 409. A consulta de fontes
no Chromium e o reenvio após conflito foram conferidos. Em `frontend`, o comando abaixo
passou com 59 testes, incluindo as regressões de 2xx, 409 e espera fracionária.

```powershell
node node_modules/vitest/vitest.mjs run --configLoader native --pool=threads src/features/research/AssistantPage.stream.test.tsx src/features/research/sendChat.test.ts src/features/research/api.test.ts
```

| Aceite | Evidência |
|---|---|
| AC01, AC04, AC05 | Quatro cenários no navegador, descritos acima |
| AC02, AC03 | Provedor e stream com reset, orçamento insuficiente, bloqueio tardio e falha de gravação |
| AC06, AC07 | Relógio simulado, atraso antes dos cabeçalhos, pings, consulta travada, limite global, falhas definitivas e reenvio manual |
| AC08 | Leitura concorrente no PostgreSQL, comparação, ausência, outra conta, exclusão, expiração, divergência de tentativa e conversa |
| AC09 | Saída e troca de conversa durante transmissão e consulta, 401 e resposta tardia |
| AC10 | Parcial. Testes de DOM da região de anúncio, inclusive primeira resposta, recuperação e navegação. Falta confirmar o áudio com leitor de tela real |
| AC11 | Cliente anterior com progresso, cliente novo sem progresso, rota JSON e replay |
| AC12 | Captura de accepted, pending, recovered e failed com marcadores privados ausentes. Saída INFO verificada no Uvicorn |

### Portões e documentação

As dependências foram instaladas com `uv sync --locked --extra dev` e `npm ci`. A execução
de `node .agents/scripts/gates.mjs --skip-install` usou `TEST_DATABASE_URL` em PostgreSQL 18
local isolado, separado do banco do fluxo no navegador.

- Backend com 811 testes aprovados e 4 pulados. Dois casos de plano de consulta exigem
  PostgreSQL na parametrização com SQLite e dois de inicialização POSIX não rodam no Windows.
  Os avisos de depreciação são de TestClient e do adaptador datetime do SQLite. O lint
  identificou a formatação de um import de teste. Após correção com Ruff, passou em
  `node .agents/scripts/gates.mjs --skip-install --scope backend --only lint`.
- Complexidade com 7 testes aprovados e baseline respeitado. O relatório local
  `backend/.venv/Scripts/python.exe .agents/skills/cyclomatic-complexity/scripts/complexity_report.py backend/app --changed origin/develop`
  anterior ao commit analisou 244 blocos, média 3,32 e nenhum bloco de nível D ou superior.
- Frontend com lint e build aprovados. Na primeira execução, 1.009 testes passaram e um caso
  do dashboard excedeu 15 s em `detail.test.tsx` ao cancelar a ação de parar o monitoramento.
  A repetição com `VITEST_MAX_WORKERS=3` e
  `node .agents/scripts/gates.mjs --scope frontend --only test --skip-install`
  passou com todos os 1.010 testes em 70 arquivos, sem mudar os limites de tempo.
- Automação com 117 testes aprovados, harness e orçamento de imagens verdes.
- `node .agents/scripts/docs-impact.mjs` identificou os guias de backend, frontend e arquitetura.
  Os três foram atualizados. A conferência de 88 links locais e das cercas Markdown passou.
  AGENTS.md e CLAUDE.md não exigiram mudanças.

## 15/12/2026 — AC10 não aprovado no Narrador do Windows

Em Chrome com o frontend de f657d2a e Narrador em português, usei o botão Enviar mensagem e escutei a saída de áudio do sistema. A API local simulou sessão e respostas. Para reproduzir, envie um texto em conversa nova, encerre o stream após 5 s de geração sem done e devolva a resposta na consulta após 11 s do envio. Repita na mesma conversa. Depois envie outra mensagem e devolva o evento de erro ai_timeout após 5 s.

| Cenário | Fala observada |
| --- | --- |
| Nova, com queda | Uma recuperação e o título da conversa. Não ouvi o preparo nem a resposta final, embora a região de anúncio contivesse a resposta. |
| Existente, com queda | Uma recuperação e uma resposta completa. Não ouvi o preparo. |
| Existente, erro | Uma leitura de “A IA demorou para responder.” Não ouvi o preparo. |

Não ouvi etapas de geração, consultas nem mensagens antigas. O ensaio não cobriu sucesso sem queda nem erro em conversa nova. Investigar se a perda de foco durante o envio e o foco no título após a navegação interrompem a fala. Repetir a matriz completa após a correção. O PR #442 já foi integrado em develop com CI aprovado.

## 15/12/2026 — Correção do AC10 após a integração do PR #442

O teste de foco falhou porque o navegador desabilitava o botão nativamente durante o envio. O teste de abertura de conversa também falhou porque o título recebia o foco durante a primeira resposta, inclusive em StrictMode. A revisão detectou uma regressão ao navegar na mesma rota. O foco no título agora depende da mudança do caminho e ignora a abertura automática. A troca de conversa continua limpando o anúncio.

A escuta no Chrome com Narrador do Windows em português demonstrou que preservar o botão e retirar o foco automático do título ainda deixava o preparo inaudível. Com 400 ms de espera, a leitura do botão ainda se sobrepunha ao preparo. Os testes de desfecho rápido mostraram também que cancelar o aviso perdia o preparo. A versão seguinte separou as transições de foco dos anúncios em 1,2 s e combinou o texto pendente com o desfecho rápido. O envio, o progresso visual, a recuperação e a apresentação do resultado continuam imediatos.

Ao clicar diretamente após digitar, o botão ainda tomava o foco. O teste de regressão confirmou a perda de foco do campo. O clique primário agora preserva o campo focado e o deixa somente para leitura durante o envio. O teste confirma também a retomada da edição após erro. A revisão independente das correções terminou sem bloqueios.

### AC10 aprovado no Chrome com Narrador do Windows em português

Escuta da saída de áudio do sistema em janela de visitante, com o frontend real servido por Vite e API e conta fictícias. Usei Tab e Enter no botão ou clique direto a partir do campo. Para o sucesso normal, a simulação emitiu progresso e done após 5 s. Para a recuperação, encerrou o corpo após 5 s e respondeu à consulta com 202 até o resultado ficar disponível aos 11 s. Para os casos rápidos, devolveu done ou erro ai_timeout em 100 ms.

| Conversa | Caso | Fala do Assistente na versão corrigida |
| --- | --- | --- |
| Nova | Normal por teclado e rápida por clique | Preparo e resposta uma vez em cada envio |
| Nova | Queda por clique | Preparo, recuperação e resposta uma vez cada |
| Nova | Erro rápido por clique | Preparo e mensagem de erro uma vez cada |
| Existente | Normal por clique | Preparo e resposta uma vez cada |
| Existente | Queda por teclado | Preparo, recuperação e resposta uma vez cada |
| Existente | Erro rápido por teclado | Preparo e mensagem de erro uma vez cada |

Não ouvi etapas visuais, consultas ou histórico. Além dos anúncios da aplicação, o Narrador informou mudanças do controle e o título da janela. No erro rápido com o campo focado, ouvi também duas vezes a palavra digitada “erro” após a mensagem “A IA demorou para responder”, que foi lida uma vez. A mesma mensagem com o foco no botão não teve esse complemento. A escuta cobre este navegador e leitor. Não cobre NVDA, VoiceOver, nem envios sucessivos em menos de 1,2 s.

Em frontend, passaram 55 testes com o comando abaixo. O detector de design não apontou achados no diretório research.

~~~powershell
node node_modules/vitest/vitest.mjs run --configLoader native --pool=threads src/features/research/AssistantPage.a11y.test.tsx src/features/research/AssistantPage.stream.test.tsx src/assistant.test.tsx src/features/research/HistoryPage.test.tsx
~~~

Na primeira execução completa, o lint incluiu o servidor temporário e a suíte encontrou o teste de regressão ainda em fase de falha. Retirei o servidor do diretório do frontend. Após a correção final, com VITEST_MAX_WORKERS=3, `node .agents/scripts/gates.mjs --scope frontend --skip-install` aprovou lint, 1.017 testes em 70 arquivos e build, inclusive as verificações de catálogo e fontes. O Vite avisou sobre chunks maiores que 500 kB. O servidor de escuta bloqueou fontes locais fora da lista permitida, portanto a escuta não atesta paridade visual.

`node .agents/scripts/docs-impact.mjs` indicou docs/apps/frontend.md, atualizado após a revisão. AGENTS.md e CLAUDE.md foram conferidos e não precisaram de alteração.
