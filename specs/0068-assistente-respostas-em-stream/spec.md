---
numero: 0068
titulo: Respostas do assistente em stream
tipo: melhoria
prioridade: P2
status: implementada
toca: [backend, frontend, contrato]
depende_de: [0034, 0047]
issue: https://github.com/SamiaLuvanice/bestprice/issues/350
agente_sugerido: fullstack
---

# 0068 — Respostas do assistente em stream

Issue: https://github.com/SamiaLuvanice/bestprice/issues/350

## Problema e público

Afeta toda pessoa autenticada que usa o assistente de compras (BestPrice IA, specs 0034 e
0047).

Hoje a resposta só aparece quando o modelo termina de gerar. A geração leva até 25 s por chamada
e até 50 s quando a busca na web falha e o assistente tenta de novo sem ela. Durante esse tempo a
tela mostra apenas "Preparando uma resposta…". Respostas longas parecem travadas, e a pessoa pode
desistir ou reenviar a mensagem.

Severidade: P2. É uma melhoria relevante de percepção e confiança e não bloqueia nenhuma entrega.

## Decisões do responsável (03/12/2026)

- **Saída ou cancelamento durante a resposta:** o servidor conclui a geração e salva a conversa,
  como já acontece hoje quando a aba é fechada. O uso conta uma vez na cota.
- **Falha da busca na web depois de o texto começar a aparecer:** o texto parcial é descartado na
  tela e a resposta recomeça sem busca na web, dentro do mesmo orçamento total de tempo.
- **Botão "Parar resposta":** fica fora desta spec. Cancelar é sair da página ou trocar de
  conversa. Um controle explícito pode virar outra tarefa, depois de ter referência no Figma.

## Resultado esperado

Ao enviar uma mensagem, a pessoa vê a resposta do assistente surgir aos poucos, enquanto o modelo
gera. Quando a geração termina, a tela mostra a mensagem salva, com as fontes da busca na web
quando houver. Os erros aparecem com a mesma linguagem de hoje. Quem usa o contrato atual, sem
streaming, continua recebendo a resposta completa de uma vez.

## Escopo

- Inclui:
  - rota de envio de mensagem que entrega a resposta em partes, por Server-Sent Events, com
    eventos de trecho, de recomeço, de conclusão e de erro;
  - exibição incremental da resposta na tela do assistente, com o cartão de mensagem existente;
  - preservação de idempotência, cota, retenção, grounding e fallback das specs 0034 e 0047;
  - entrega do stream sem cache, sem compressão e sem buffering intermediário;
  - contrato REST documentado com o formato dos eventos.
- Não inclui: WebSockets ou comunicação bidirecional; streaming da análise de comparações
  (`/comparisons/{id}/analyze`); troca de provedor ou de modelo; botão "Parar resposta";
  animação ou elemento visual novo; remoção do contrato atual sem streaming.

## Contrato (resumo; detalhes no plan.md)

- `POST /api/ai/chat` continua igual (JSON).
- Rota nova `POST /api/ai/chat/stream` com o mesmo corpo. Ela responde `200` com
  `Content-Type: text/event-stream` quando o envio é aceito ou quando repete um envio concluído.
- Eventos:
  - `delta`: traz só o texto novo;
  - `reset`: sem dados; o cliente descarta o texto parcial;
  - `done`: traz exatamente o mesmo objeto que `POST /api/ai/chat` devolve hoje;
  - `error`: traz o formato de erro padrão da API (`code`, `message`, `retry_after_seconds`),
    com o `status` HTTP equivalente.
- O `request_id` é um só para as duas rotas. Um envio iniciado por uma delas pode ser repetido
  pela outra, e cada uma responde no seu próprio formato.

## Regras de comportamento

1. **Ordem dos eventos:** um stream bem-sucedido entrega zero ou mais `delta`. Pode vir um
   `reset`, seguido de novos `delta`. O stream termina com exatamente um `done`. Um stream com
   falha termina com exatamente um `error`. Nenhum evento chega depois do evento final.
2. **A conclusão manda:** ao receber `done`, a interface substitui o texto parcial pela mensagem
   do assistente que veio no evento, com as fontes. A tela final é igual à conversa recarregada.
3. **Tempo:**
   - cada chamada ao modelo tem um teto de 25 s de duração total, do envio ao último trecho, e
     não apenas de silêncio entre trechos;
   - sem busca na web, o teto da geração é 25 s;
   - com busca na web, a chamada com busca e o recomeço sem busca dividem um orçamento total de
     50 s, e o recomeço só começa se restarem pelo menos 5 s;
   - os dois tetos ficam abaixo da janela de 90 s da tentativa;
   - estourar o teto termina o stream com `ai_timeout`.
4. **Erro durante o stream:**
   - qualquer erro depois que o stream abriu, do provedor (`ai_timeout`, `ai_unavailable`,
     `ai_rate_limited`, `ai_invalid_response`) ou do servidor ao salvar (`research_unavailable`,
     conversa excluída durante a geração, tentativa expirada), chega como `error` no formato
     padrão;
   - a interface remove o texto parcial e mostra só a mensagem de erro;
   - nenhuma mensagem do assistente é salva para a tentativa, que fica registrada como falha, como
     hoje;
   - a validação da resposta continua a atual (término normal, tamanho máximo, texto não vazio,
     grounding válido) e é aplicada ao texto completo.
5. **Erros antes do stream:** os erros abaixo respondem com o status HTTP e o corpo de erro atuais,
   sem abrir stream:
   - validação, autenticação ou conversa inexistente;
   - assistente desligado ou limite diário atingido;
   - qualquer caso de repetição listado na regra 8 que não seja o de envio concluído.
6. **Recomeço:**
   - com a busca na web ligada, qualquer falha da chamada com busca, antes ou depois do primeiro
     trecho, gera um `reset` e o recomeço sem busca, respeitando a regra 3;
   - a conclusão informa o grounding como indisponível, como hoje;
   - uma falha da chamada sem busca, ou do recomeço, é erro (regra 4).
7. **Saída e queda de conexão:**
   - Se a conexão cair antes do evento final, o servidor conclui a geração e salva a conversa
     normalmente, sem registrar erro de servidor.
   - Até a conclusão, a resposta não aparece na conversa recarregada. Uma conversa nova só passa a
     existir, e a aparecer em "Recentes", depois de concluída.
   - Se a conexão cair com a pessoa ainda na página, a interface remove o texto parcial e mostra a
     mensagem atual de falha de conexão. O `request_id` é mantido, e tentar de novo recebe a
     resposta salva ou `request_in_progress`.
   - Se a pessoa trocar de conversa ou sair da tela, os eventos restantes daquele envio deixam de
     ser exibidos.
8. **Repetição do mesmo `request_id`** (nas duas rotas):

   | Situação da tentativa | `POST /api/ai/chat` | `POST /api/ai/chat/stream` |
   |---|---|---|
   | Concluída | `200` com o resultado salvo (hoje) | `200` stream com um único `done` igual ao resultado salvo |
   | Falhou | Erro salvo, com o status salvo (hoje) | O mesmo erro HTTP, sem stream |
   | Em andamento há menos de 90 s | `409 request_in_progress` (hoje) | `409 request_in_progress`, sem stream |
   | Em andamento há 90 s ou mais | `504 ai_timeout` (hoje) | `504 ai_timeout`, sem stream |
   | Identificador usado para outro conteúdo ou com mais de 24 h | `409 research_conflict` (hoje) | `409 research_conflict`, sem stream |

   Nenhuma repetição chama o provedor ou consome cota.
9. **Recursos do servidor:** uma geração em andamento não impede o atendimento de outras
   requisições nem retém recursos compartilhados do servidor enquanto espera o modelo.
10. **Rede intermediária:** o stream é entregue sem cache, sem compressão e sem buffering por proxy
    ou CDN.
11. **Estado em andamento e acessibilidade:**
    - "Preparando uma resposta…" continua até o primeiro trecho;
    - depois, o texto aparece no cartão de mensagem do assistente que já existe, e a área fica
      marcada como ocupada para tecnologias assistivas;
    - os trechos não são anunciados um a um;
    - ao concluir, a resposta completa é anunciada uma vez, como acontece hoje quando ela aparece
      inteira;
    - não há animação nova, então `prefers-reduced-motion` continua respeitado.

## Critérios de aceite

- [x] **AC01 — Primeiro trecho antes do fim:** dado uma pessoa autenticada com o assistente
  habilitado, quando ela envia uma mensagem, então o primeiro trecho aparece na interface antes do
  fim da geração. Demonstrável com um provedor simulado que entrega trechos espaçados no tempo.
- [x] **AC02 — Conclusão igual ao salvo:** quando a geração termina, o backend envia `done` com
  `conversation_id`, `request_id`, as duas mensagens salvas e o grounding. A tela final mostra o
  mesmo texto e as mesmas fontes que `GET /api/ai/conversations/{id}` devolve.
- [x] **AC03 — Erro durante o stream:** dado um erro do provedor (timeout, indisponibilidade,
  cota ou resposta inválida) ou do servidor ao salvar, depois que o stream abriu, então o cliente
  recebe `error` com `status`, `code` e `message` em português. A interface remove o texto parcial
  e mostra a mensagem, e nenhuma mensagem do assistente fica salva para aquela tentativa.
- [x] **AC04 — Erros antes do stream:** dado uma requisição sem sessão, com mensagem inválida, para
  conversa de outra pessoa, com o assistente desligado ou com o limite diário atingido, então a
  resposta da rota de stream usa o status HTTP e o corpo de erro atuais, sem abrir stream.
- [x] **AC05 — Queda de conexão:** dado um stream em andamento, quando a conexão cai, então o
  servidor não registra erro de servidor, conclui a geração e salva a conversa, e a conversa
  recarregada mostra a resposta completa. Com a pessoa ainda na página, a interface mostra a
  mensagem de falha de conexão e mantém o `request_id` para a nova tentativa.
- [x] **AC06 — Repetição:** cada linha da tabela da regra 8 é demonstrada na rota de stream. A
  repetição de um envio concluído não chama o provedor nem aumenta a cota. Um envio iniciado por
  uma rota e repetido pela outra devolve o mesmo resultado.
- [x] **AC07 — Recomeço sem busca:** dado a busca na web ligada e a chamada com busca falhando
  depois de já ter entregue trechos, então o cliente recebe `reset` e a interface descarta o texto
  parcial e mostra a resposta sem busca. A conclusão informa grounding indisponível. Sem os 5 s
  mínimos restantes no orçamento de 50 s, o stream termina com `ai_timeout`.
- [x] **AC08 — Tempo:** uma chamada que continua entregando trechos além de 25 s termina com
  `ai_timeout`, e nada é salvo. Demonstrável com relógio e provedor simulados.
- [x] **AC09 — Contrato atual preservado:** `POST /api/ai/chat` continua respondendo o mesmo JSON
  de hoje, e os testes existentes do assistente seguem verdes.
- [x] **AC10 — Troca de conversa:** quando a pessoa troca de conversa ou sai da tela durante o
  stream, os trechos restantes não aparecem em outra conversa.
- [x] **AC11 — Acessibilidade:**
  - "Preparando uma resposta…" continua anunciado até o primeiro trecho;
  - durante o stream, a área da resposta está marcada como ocupada e os trechos não são anunciados
    um a um;
  - a resposta concluída é anunciada uma vez;
  - nenhuma animação nova é introduzida.
- [x] **AC12 — Recursos do servidor:** com um stream aguardando o provedor simulado parado, outra
  requisição autenticada à API responde normalmente.
- [x] **AC13a — Sem buffering (local):** a resposta de stream traz `text/event-stream` e
  `Cache-Control: no-cache` e não é comprimida. Atrás do proxy local da aplicação, os trechos
  chegam ao cliente aos poucos.
- [x] **AC13b — Sem buffering (Stage):** no Stage, o primeiro trecho chega ao navegador antes do
  fim da geração. Este critério depende da promoção e da IA habilitada no Stage. Fica registrado
  como pendência pós-release em `verification.md` e não bloqueia o status `implementada`.
- [x] **AC14 — Testes:**
  - backend: stream com sucesso, erro do provedor durante o stream, recomeço sem busca, teto de
    tempo e repetição;
  - frontend: renderização incremental, recomeço, erro, queda de conexão e troca de conversa.

## Suposições e perguntas em aberto

- **Figma:** não foi consultado nesta sessão. A spec não cria elemento visual: o texto parcial usa
  o cartão de mensagem existente, e "Preparando uma resposta…" continua como está. Se o Figma
  tiver um estado específico para resposta em andamento, ele vira tarefa separada.
- **Termos do Google:** a 0047 exige mostrar a resposta com busca junto das sugestões de pesquisa.
  O texto parcial é transitório: a resposta final só aparece com as sugestões, depois de `done`.
  O plano registra a consulta aos termos vigentes sobre exibição durante a geração e, se eles
  proibirem, a resposta com busca deixa de ser exibida aos poucos.

## Riscos e dependências

- **Autenticação por cookie:** `EventSource` não envia corpo em POST. A decisão técnica sobre o
  cliente fica no `plan.md`.
- **Render e Cloudflare:** compressão ou buffering intermediário podem anular o streaming
  (AC13b).
- **Gemini em stream:** o grounding pode chegar só no último trecho, e o comportamento da cota
  gratuita pode ser diferente. O plano confere isso na documentação oficial antes do Red.
- **API acordando (specs 0061/0062):** o aviso de despertar continua valendo para o envio. O stream
  só começa depois que a API responde.
