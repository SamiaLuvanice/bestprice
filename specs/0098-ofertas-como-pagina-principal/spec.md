---
numero: 0098
titulo: Ofertas como página principal
tipo: melhoria
prioridade: P1
status: rascunho
toca: [frontend]
depende_de: [0085, 0090, 0091, 0097]
---

# 0098 — Ofertas como página principal

[Issue #531](https://github.com/SamiaLuvanice/bestprice/issues/531) · etapa 2 de 7 da retirada do monitoramento

> **Aguarda o Figma.** Em 30/12/2026, a responsável pelo produto decidiu atualizar e aprovar os
> quadros antes da implementação. A lista está em [figma.md](figma.md). Os textos marcados com
> "proposta" também dependem dessa aprovação.

## Problema

A [0097](../0097-ofertas-como-proposta-central/spec.md) tornou Ofertas a página principal, mas quem
entra ainda chega ao Dashboard, e a marca da área logada leva ao Assistente. O menu, o Dashboard e a
própria vitrine convidam a pessoa a monitorar preços, função que será retirada.

## Comportamento esperado

**Entrada.** Após login ou cadastro sem destino pedido, a pessoa chega às ofertas. `/app` e a marca da
área logada também levam a elas. Quem pediu um endereço válido antes de entrar volta a ele, inclusive
se for o Dashboard ou o monitoramento.

**Navegação.** O menu lateral e o móvel mostram, nesta ordem: Ofertas, Assistente IA e Histórico.
Monitoramento sai dos dois e do Dashboard.

**Sem ofertas para mostrar.** A vitrine vazia e a desligada explicam a situação e oferecem conversar com
o Assistente (proposta). Falhas temporárias continuam oferecendo nova tentativa.

**Ofertas salvas.** O texto informa que salvar não acompanha o preço nem envia avisos (proposta), sem
citar monitoramento.

**Endereços antigos.** O monitoramento continua funcionando por acesso direto até a #535, com o título
correto da página e sem item marcado no menu.

## Critérios de aceite

- [ ] **AC01** — Sem destino pedido ou com destino inválido, login, cadastro e `/app` levam a `/app/ofertas`.
- [ ] **AC02** — Com um destino válido, como `/app/history`, `/app/dashboard` ou `/app/monitoring`, a pessoa chega a ele após entrar.
- [ ] **AC03** — Com sessão, `/login`, `/cadastro` e a ação de entrar da landing levam a `/app/ofertas`.
- [ ] **AC04** — A marca da área logada leva a `/app/ofertas` no desktop e no celular, e seu nome acessível indica esse destino.
- [ ] **AC05** — Os dois menus têm exatamente Ofertas, Assistente IA e Histórico, nesta ordem. Nenhum link do Dashboard leva ao monitoramento.
- [ ] **AC06** — Na vitrine vazia e na desligada (`503`), não há menção a monitoramento nem a acompanhar anúncio, e a ação oferecida leva ao Assistente.
- [ ] **AC07** — Com erro de rede ou fonte indisponível, a vitrine continua oferecendo nova tentativa.
- [ ] **AC08** — Ofertas salvas não citam monitoramento e deixam claro que salvar não acompanha o preço nem avisa.
- [ ] **AC09** — `/app/monitoring`, um detalhe, `/app/monitoring/alerts`, `/produtos` e `/alertas` abrem por acesso direto, e o título da página não diz "Dashboard".
- [ ] **AC10** — A página inexistente dentro de `/app` oferece voltar às ofertas.
- [ ] **AC11** — Em 1440 e 390 px, a tela corresponde aos quadros aprovados, sem rolagem horizontal. Foco inicial, ordem do teclado, Esc e atalho para o conteúdo continuam funcionando.

## Fora de escopo

- Textos e ações de monitoramento da landing, do login, do cadastro e do SEO (#532).
- Respostas do Assistente (#533).
- Remoção de código, API ou dados (#535 e #536) e do comparador (0096).
- Abrir ofertas a quem não entrou e promover para Stage, que espera a #469.

## Pontos em aberto

- **O Dashboard deixa de ter entrada própria.** Hoje se chega a ele pelo login ou pelo endereço, e ele
  não está no menu. Ele continua funcionando por acesso direto até a #535.
- **O comparador perde a entrada que tinha pelo Dashboard.** Comparações salvas continuam no endereço
  próprio. Como a 0097 decidiu descontinuá-lo, a proposta é não criar outra entrada.
