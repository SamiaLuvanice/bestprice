---
numero: 0097
titulo: Ofertas como proposta central e retirada do monitoramento
tipo: melhoria
prioridade: P1
status: implementada
toca: [docs]
depende_de: [0013, 0083, 0090]
---

# 0097 — Ofertas como proposta central e retirada do monitoramento

[Issue #530](https://github.com/SamiaLuvanice/bestprice/issues/530) · etapa 1 de 7 da retirada do monitoramento

## Problema

O BestPrice foi definido como um monitor de preços por link. Essa promessa depende de ler anúncios
de terceiros na API oficial do Mercado Livre. Na #127, as leituras autenticadas de dois anúncios
retornaram 403, sem causa confirmada. Enquanto isso, a vitrine de ofertas foi construída (0084 a 0091).

A visão do produto, a spec 0013 e várias tarefas abertas ainda tratam o monitoramento como central.
Sem uma decisão registrada, cada etapa da retirada precisaria decidir de novo o que sai, o que fica
e o que Stage mostra.

## Decisões de produto

A responsável pelo produto tomou as decisões D3 a D6 em 30/12/2026. D1 e D2 seguem a proposta da
Issue #530 e são confirmadas na aprovação do PR desta spec.

### D1 — Proposta de valor

**A pessoa encontra ofertas do Mercado Livre Brasil no BestPrice, entende o que se sabe sobre o preço
e segue para a loja quando decidir comprar.**

O BestPrice deixa de monitorar preços, criar alertas e enviar notificações. O favorito guarda uma
oferta para rever depois. Ele não acompanha o preço nem avisa.

### D2 — Página principal

Página principal é o destino após login e cadastro: Ofertas, em `/app/ofertas`. A landing pública
continua em `/`, inclusive para quem tem sessão. Um endereço de retorno válido continua respeitado.
Ofertas segue exigindo conta.

### D3 — Stage espera a fonte real

- As etapas 2 a 5 podem entrar em `develop`. A promoção para Stage espera a #469 conectar uma
  fonte autorizada, e a #535 só começa depois dela. Não haverá página provisória.
- A promoção leva `develop` inteira. A espera começa quando a #531 for integrada e alcança também
  mudanças sem relação com as ofertas, inclusive correções. O que precisar chegar a Stage antes deve
  ser promovido antes da #531.
- Dados fictícios continuam proibidos em Stage e Produção.
- Se a #469 for negada ou não tiver prazo, esta decisão volta à responsável pelo produto. Uma
  correção urgente em Stage durante a espera também exige decisão dela.

### D4 — Dados do monitoramento serão apagados sem backup

- Vínculos, histórico de preços, eventos, alertas, notificações, produtos monitorados e registros do
  worker serão apagados na #536, sem cópia de segurança. **A perda é definitiva.**
- A remoção só ocorre com a release da #535 estável em Stage, nenhum código implantado usando esses
  dados e nova confirmação da responsável pelo produto no momento de aplicar.
- Até lá, os dados ficam intactos.
- Contas, sessões, ofertas, favoritos, conversas e comparações salvas não são afetados. As comparações
  seguem a retenção atual de 90 dias, e seu destino final cabe à 0096.
- Esta decisão substitui o critério de backup escrito na #536 e a preservação de histórico da 0013.

### D5 — A integração OAuth do Mercado Livre será retirada

- Ela sai com o monitoramento na #535, incluindo a revogação da autorização e dos segredos. A
  credencial guardada é apagada na #536.
- Ela não servirá de fonte à #469. A leitura de terceiros não foi comprovada, e a
  [0083](../0083-viabilidade-fonte-ofertas/fontes.md) não comprovou nessa API o direito de uso nem uma
  busca geral de ofertas de terceiros.
- Se a API oficial voltar a ser opção, uma nova spec a reintroduz.
- Nenhuma outra fonte fica aprovada aqui. A spec da #469 precisa comprovar os direitos de uso e
  revisar a exigência de API oficial da 0013. O marketplace continua sendo só o Mercado Livre Brasil,
  e scraping continua vedado.

### D6 — Assistente só consulta ofertas, e o comparador sai

- O Assistente passará a buscar apenas nas ofertas em vigor. Não consultará anúncios monitorados.
- O comparador será descontinuado.
- As duas mudanças pertencem à spec 0096, hoje um rascunho local sem Issue. Antes de seguir, ela
  precisa retirar os anúncios monitorados do catálogo. Até sua entrega, o Assistente e o comparador
  atuais continuam funcionando.

## O que sai e o que permanece

| Parte | Destino | Etapa |
|---|---|---|
| Monitoramento na navegação e como destino do login | Sai | #531 |
| Promessa de monitoramento em landing, login, cadastro e SEO | Sai | #532 |
| Respostas do Assistente que ensinam a monitorar | Saem | #533 |
| Telas e API de monitoramento, alertas, notificações e dashboard; worker | Saem | #535 |
| Integração OAuth do Mercado Livre | Sai | #535 |
| Dados do monitoramento e credencial OAuth | Apagados sem backup | #536 |
| Comparador | Sai | 0096 |
| Ofertas e favoritos | Permanecem | — |
| Assistente e histórico de conversas | Permanecem, com a busca da 0096 | 0096 |
| Conta, sessão e privacidade | Permanecem | — |
| Prontidão e alertas operacionais | Permanecem, sem exigir o worker | #534 |

## Ordem das etapas

1. **#530** — esta decisão.
2. **#531** — Ofertas como página principal.
3. **#532** — landing, login, cadastro e SEO.
4. **#533** — respostas e proteções do Assistente. A 0096 altera as mesmas respostas; a que vier
   depois parte do resultado da outra.
5. **#534** — separação do código compartilhado e da prontidão.
6. **Portão: #469** — fonte autorizada conectada. Só então `develop` é promovida para Stage, e a
   **#471** homologa a vitrine lá.
7. **#535** — remoção de telas, API, worker e OAuth, depois que a prontidão da #534 estiver em Stage.
8. **#536** — remoção dos dados, depois que a #535 estiver estável em Stage.

A #470 não depende do portão. Convém executá-la após a #531, para demonstrar a página principal nova.

## Impacto nas tarefas abertas

São recomendações. Nenhuma Issue ou PR é encerrada ou editada por esta spec.

| Item | Recomendação | Motivo e ajuste |
|---|---|---|
| [#127](https://github.com/SamiaLuvanice/bestprice/issues/127) — validar a API oficial | **Encerrar** como não planejada | Valida uma integração que será retirada (D5). |
| [PR #146](https://github.com/SamiaLuvanice/bestprice/pull/146) — evidências da #127 | **Encerrar** sem merge | O rascunho perde o objetivo. A 0083 cita suas evidências por commit, e o PR fechado as mantém consultáveis. |
| [#516](https://github.com/SamiaLuvanice/bestprice/issues/516) — agendamento em Stage | **Ajustar** | O agendamento dos alertas permanece. O do worker só precisa evitar alerta falso até a #535. Retirar do aceite os sete dias de observação do worker e o investimento novo no aviso externo de heartbeat, também na spec 0093. O check já criado no Healthchecks.io é desativado na #535. |
| [#458](https://github.com/SamiaLuvanice/bestprice/issues/458) — épico de ofertas | **Ajustar** e manter P1 | Passa a ser a frente central. Remover a garantia de que o acompanhamento por URL continua e indicar a #469 como caminho crítico. |
| [#470](https://github.com/SamiaLuvanice/bestprice/issues/470) — demonstração local | **Ajustar** e manter P1 | Começar pela página principal nova. Retirar a regressão da jornada por URL e das notificações. |
| [#471](https://github.com/SamiaLuvanice/bestprice/issues/471) — homologação em Stage | **Ajustar** e manter P1 | Vira a primeira homologação da nova página principal. O comparativo com o worker vale só enquanto ele existir. A reversão não pode contar com o monitoramento como alternativa. |

Outras tarefas também precisam de ajuste:

- **#469:** retirar as referências à #127 e à capacidade reservada ao worker.
- **#535:** retirar o comparador do fluxo de ponta a ponta, se a 0096 já o tiver removido.
- **#536:** trocar o critério de backup pela decisão D4.
- **#402, #434 e #468:** rever quando a 0096 tiver Issue, pois tratam de pesquisa na web, ações e
  explicações do Assistente.

## Critérios de aceite

- [x] **AC01** — A spec registra a proposta de valor, o que sai, o que permanece e a ordem das sete etapas.
- [x] **AC02** — A spec define o destino após login e cadastro e o papel de `/`.
- [x] **AC03** — A spec diz o que acontece em Stage sem fonte real, quando a espera começa e o que fazer se a fonte for negada.
- [x] **AC04** — A spec define o destino dos dados e da integração OAuth e responde se ela pode servir de fonte à #469.
- [x] **AC05** — O contexto do produto e as regras lidas pelos agentes apresentam Ofertas como proposta central e distinguem a direção do que ainda está implementado.
- [x] **AC06** — Quem abre a 0013 encontra, antes do conteúdo, o aviso de que esta spec a revisa e em quais pontos.
- [x] **AC07** — #127, #516, #458, #470, #471 e PR #146 têm recomendação de manter, ajustar ou encerrar, com motivo.
- [x] **AC08** — Nenhum código da aplicação muda, e nenhuma dessas Issues ou o PR #146 é encerrado por esta entrega.

## Fora de escopo

- Mudar código, configuração, dados ou credenciais. Cada etapa seguinte terá sua própria spec quando alterar comportamento.
- Escolher, contratar ou contatar uma fonte de ofertas.
- Editar ou encerrar as tarefas avaliadas, o que depende de confirmação da responsável pelo produto.

## Riscos e pontos em aberto

- **Falta definir quando ligar o cadastro.** Ele fica desligado por padrão até a integração do Mercado
  Livre funcionar, condição da 0048 que a D5 torna impossível. A responsável pelo produto precisa
  escolher a nova condição antes da #532. Até lá, o cadastro não muda.
- **Stage pode ficar parado por tempo indeterminado.** A #469 depende de autorização de terceiros, e a
  0083 ainda não tinha proposta nem contato enviado. Não há data-limite definida para rever D3.
- **O monitoramento ficará visível em Stage durante a espera**, com novos cadastros de anúncio ainda bloqueados.
- **Sem backup, um erro na #536 não tem recuperação.** A confirmação final deve informar a contagem de
  registros que serão apagados.
