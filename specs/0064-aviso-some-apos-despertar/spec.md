---
numero: 0064
titulo: Aviso some depois que o navegador acorda a API
tipo: melhoria
prioridade: P2
status: implementada
toca: [frontend]
depende_de: [0061, 0062]
issue: https://github.com/SamiaLuvanice/bestprice/issues/348
---

# 0064 — Aviso some depois que o navegador acorda a API

Issue: https://github.com/SamiaLuvanice/bestprice/issues/348

## Problema e público

Na verificação do AC07 da spec 0062 em Stage (26/11/2026, uma medição), o pedido direto do
navegador acordou a API, mas a tela de login não percebeu a tempo:

- a janela de espera da 0061 abriu às 19:55:49 com a primeira indisponibilidade;
- o pedido direto terminou às 19:56:21 (32 s): a API acordou;
- o proxy do Pages ainda respondeu `429`/`502` por cerca de 50 s e só estabilizou às 19:57:15;
- a janela de 60 s terminou às 19:56:49, antes de alguma tentativa passar. O formulário ficou na
  tela com o aviso de indisponibilidade, que não some sozinho.

Afeta quem abre `/login` ou `/cadastro` em Stage com a API hibernando: a pessoa vê um aviso de
erro com a API já acordada e precisa agir ("Tentar novamente" ou enviar o login) para sair dele.

## Resultado esperado

Quando o pedido direto da 0062 recebe resposta (a API acordou), a verificação de sessão e a do
cadastro que ainda estão sem decisão ganham uma nova janela de novas tentativas, contada a partir
desse momento. No cenário acima, a nova janela iria de ~19:56:21 a ~19:57:21 e alcançaria o proxy
estável: o aviso some sem ação da pessoa.

## Decisões (28/11/2026)

- **Gatilho:** só a resposta do pedido direto abre a nova janela. Falha do pedido (rede,
  bloqueio, tempo esgotado de 60 s) não abre: nada indica que a API acordou, e vale a 0061.
- **Limites:** a nova janela tem os mesmos limites da 0061 (60 s, até 6 novas tentativas, mesmos
  atrasos), começa com uma tentativa imediata e substitui a janela em curso, se houver.
- **Sem cascata:** a nova janela não faz outro pedido direto. Cada pedido direto abre no máximo
  uma nova janela por consulta.
- **Ambientes:** sem `VITE_API_ORIGIN` não há pedido direto e, portanto, nenhuma nova janela.

## Critérios de aceite

- [x] **AC01 — Nova janela após o despertar:** dada uma consulta (sessão ou cadastro) sem decisão
  numa tela do escopo da 0061, quando o pedido direto recebe resposta, então a consulta é tentada
  de novo de imediato, sem ação da pessoa, e uma nova janela de 60 s com até 6 novas tentativas
  começa a contar desse momento — com a janela anterior ainda em curso ou já terminada. Se uma
  tentativa já estiver em voo, ela vale como a tentativa imediata e, se falhar, as seguintes
  seguem os atrasos da 0061 dentro da nova janela (revisão R1).
- [x] **AC02 — Aviso some:** se uma tentativa da nova janela for respondida pela API, o aviso some
  e a tela segue a decisão (formulário, sessão ou erro definitivo), como na 0061.
- [x] **AC03 — Limites explícitos:** a nova janela não faz novo pedido direto; ao terminar sem
  resposta, a tela mostra o mesmo erro com "Tentar novamente" da 0061. Nunca há duas requisições
  da mesma consulta em voo.
- [x] **AC04 — Só com resposta:** se o pedido direto falhar ou esgotar o tempo, nenhuma nova janela
  é aberta e o comportamento da 0061/0062 é mantido.
- [x] **AC05 — Consulta já decidida:** se a consulta já foi decidida (resposta, login, cadastro,
  logout) ou a tela saiu do escopo quando o pedido direto termina, nada muda.
- [x] **AC06 — Sem configuração:** sem `VITE_API_ORIGIN`, nada muda em relação à 0061.
- [x] **AC07 — Em Stage:** com a API de Stage hibernando, abrir `/login` apenas pelo site faz o
  aviso sumir sozinho. (Verificação em Stage após a promoção.)

## Fora de escopo

- Ping agendado, plano pago e mudanças no proxy do Pages ou no backend.
- Mudanças nos limites da janela da 0061 ou no pedido direto da 0062.
- Produção, enquanto não existir.

## Riscos

- **Espera máxima maior:** no pior caso a pessoa espera o pedido direto (até 60 s) mais a nova
  janela (60 s) antes do erro. É aceitável porque só acontece com a API respondendo ao pedido
  direto, isto é, acordando.
- **Instabilidade do proxy acima de 60 s** depois do despertar continua caindo no erro com
  "Tentar novamente". Uma única medição embasa a premissa; AC07 comprova.
