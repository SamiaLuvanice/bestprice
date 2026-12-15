---
numero: 0079
titulo: Progresso e recuperação de respostas do Assistente via SSE
tipo: melhoria
prioridade: P2
status: implementada
toca: [backend, frontend, contrato]
depende_de: [0068, 0069, 0078]
issue: https://github.com/SamiaLuvanice/bestprice/issues/441
agente_sugerido: fullstack
---

# 0079 — Progresso e recuperação de respostas do Assistente via SSE

[Issue #441](https://github.com/SamiaLuvanice/bestprice/issues/441) · P2 · Melhoria

## Problema

Quem conversa com o BestPrice IA pode esperar dezenas de segundos sem saber se a resposta está
avançando. A proteção da [0078](../0078-guardrails-do-assistente/spec.md) exige conferir toda a
geração antes de liberar o conteúdo. Durante a espera, a tela mantém “Preparando uma resposta…”.
Se a rede cair, o servidor pode concluir e salvar a conversa enquanto a pessoa vê uma falha e
precisa decidir se envia a mesma pergunta de novo. Na primeira mensagem, ela pode nem conhecer
o endereço da conversa criada.

## Comportamento esperado

A pessoa vê o que o Assistente está fazendo enquanto aguarda. Por exemplo, ao iniciar a geração,
lê “Gerando resposta…” e, durante a conferência do conteúdo, “Verificando resposta…”. Se uma
pesquisa falhar e o Assistente realmente prosseguir sem ela, a tela explica essa mudança. Habilitar
a pesquisa por si só não comprova que houve busca. O aviso de espera nunca revela a pergunta, o
raciocínio do modelo ou partes da resposta.

Se a transmissão for interrompida, a tela informa “Recuperando resposta…” e tenta obter o
resultado do mesmo envio enquanto a pessoa permanece nessa conversa. A recuperação funciona até
para a primeira mensagem e termina assim que houver resultado definitivo. Se o prazo se esgotar,
a pessoa vê que a confirmação falhou, mantém o texto digitado e pode tentar novamente.

A resposta aprovada aparece uma única vez, com as mesmas fontes, sugestões e ressalvas do
histórico. Bloqueios de segurança continuam definitivos. As etapas de progresso substituem a
expectativa de texto durante a geração da [0068](../0068-assistente-respostas-em-stream/spec.md).
A recuperação automática antecede o reenvio manual daquela spec. Permanecem as garantias de
acessibilidade da [0069](../0069-anuncio-resposta-leitor-de-tela/spec.md).

## Contrato afetado

O envio em `POST /api/ai/chat/stream` ganha um evento opcional `progress` com o campo `stage`.
A consulta autenticada `GET /api/ai/chat/requests/{request_id}` permite recuperar o resultado
ou saber se o envio ainda está em andamento. Em 202, retorna `request_id`, `state` e
`retry_after_seconds`. Em 200, retorna o mesmo resultado da conclusão do chat. Falhas usam
`error.code` e `error.message` para distinguir a indisponibilidade da consulta de uma falha
já registrada. O envio sem streaming continua compatível.

## Critérios de aceite

- [x] **AC01 — Progresso real.** Com geração e verificação pausadas separadamente, cada aviso aparece no navegador durante a etapa correspondente, antes do resultado, inclusive pelo proxy local. Esperar ou receber sinais de conexão não avança a etapa. Não há percentual inventado.
- [x] **AC02 — Pesquisa.** Com pesquisa desligada ou habilitada sem uso confirmado, a tela não afirma ter pesquisado. Se a geração recomeçar sem pesquisa, o aviso muda quando o recomeço ocorrer. Se restarem menos de 5 s para recomeçar, o erro de tempo aparece sem anunciar uma segunda geração. Um bloqueio de segurança nunca provoca essa segunda geração.
- [x] **AC03 — Segurança.** Com um trecho inicial aparentemente válido e um final bloqueado, nenhum trecho chega ao cliente ou ao histórico. Com falha ao salvar, não há texto liberado nem indicação de sucesso. O motivo seguro aparece em português.
- [x] **AC04 — Conclusão.** Em conversa nova e existente, com e sem fontes, o resultado exibido coincide com a conversa recarregada, inclusive avisos e sugestões. Há um único novo par de mensagens e a conversa nova abre no endereço correto.
- [x] **AC05 — Queda breve.** Interromper a rede antes da confirmação de um envio já reservado, durante a geração ou após salvar e antes da confirmação final. Restabelecida a rede dentro do prazo com uma consulta bem-sucedida, a resposta aparece sem ação manual, nova geração, nova cota ou duplicação. Uma tentativa ainda pendente continua em recuperação.
- [x] **AC06 — Limites.** Simular perda de rede contínua, conexão silenciosa e consulta travada. Após 30 s sem receber os cabeçalhos do envio ou 30 s sem evento ou sinal de conexão no fluxo aberto, a tela inicia a recuperação se ainda houver prazo. As consultas são sequenciais, com esperas crescentes até 8 s, respeitam a espera mínima do servidor e cessam até 90 s após o envio inicial. A tela sai da espera e oferece nova tentativa manual com a mesma identidade para a mesma mensagem dentro de 24 h.
- [x] **AC07 — Erros definitivos.** Rejeição de entrada, bloqueio, limite de cota, conflito, resposta inválida ou falha final já registrada encerram a espera sem insistência automática. Uma tentativa inexistente não dispara envio automático. Um envio ainda em andamento permite repetir manualmente com a mesma chave, ao contrário de um conflito de conteúdo. Indisponibilidade temporária da consulta permite continuar a recuperação dentro do prazo. A expiração da sessão leva ao fluxo de autenticação existente.
- [x] **AC08 — Isolamento.** Outra conta, tentativa de comparação, conversa excluída ou expirada e tentativa com 24 h ou mais não revelam conteúdo nem permitem distinguir essas situações de um identificador inexistente. Consultas simultâneas não alteram a conversa ou a cota. Uma pendência com identificador diferente ou conclusão de outra conversa é rejeitada sem exibir ou anunciar conteúdo, gerar novamente ou perder a chave original.
- [x] **AC09 — Saída.** Sair, trocar de conversa ou encerrar a sessão durante a geração ou a recuperação interrompe a leitura e as consultas. Nenhuma resposta ou anúncio tardio aparece na tela seguinte. A geração já aceita pode terminar no servidor.
- [x] **AC10 — Acessibilidade.** Em conversa nova e existente, o leitor de tela anuncia o preparo uma vez, a recuperação no máximo uma vez se ocorrer e o resultado ou erro uma vez. A recuperação é a única exceção ao silêncio da 0069 entre preparo e desfecho. Etapas visuais, sinais de conexão, consultas e histórico não são anunciados.
- [x] **AC11 — Compatibilidade.** O cliente anterior conclui o envio mesmo com eventos de progresso. O cliente atualizado conclui um envio sem esses eventos. A resposta JSON de `POST /api/ai/chat` e a repetição de envio concluído permanecem iguais.
- [x] **AC12 — Diagnóstico.** Em tentativas simuladas, a operação consegue distinguir geração aceita, consulta pendente, resultado recuperado e falha da consulta, correlacionando-as por identificador. Os registros não contêm mensagens, fontes, dados pessoais, credenciais ou conteúdo gerado.

## Fora de escopo

- Texto progressivo antes da validação, digitação simulada, porcentagens e previsão de duração.
- Recuperação automática após recarregar a página, fechar a aba ou mudar de dispositivo.
- Parar a geração no servidor, mudar provedor, retenção, cotas ou política de segurança.
- Comparações, alertas, dashboard, monitoramento de preços e conexão global permanente.

## Perguntas em aberto

Nenhuma decisão de produto bloqueante. Assume-se que recuperar o resultado salvo é suficiente
após a queda, sem reconstruir etapas perdidas. O limite de 90 s inclui a geração e a recuperação.
As mensagens de exemplo podem ser ajustadas sem alterar seu significado.
