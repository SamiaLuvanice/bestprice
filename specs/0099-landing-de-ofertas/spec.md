---
numero: 0099
titulo: Landing, entrada e SEO apresentam a descoberta de ofertas
tipo: melhoria
prioridade: P2
status: implementada
toca: [frontend]
depende_de: [0050, 0051, 0097, 0098]
---

# 0099 — Landing, entrada e SEO apresentam a descoberta de ofertas

[Issue #532](https://github.com/SamiaLuvanice/bestprice/issues/532) · etapa 3 de 7 da retirada do monitoramento

> **Design aprovado.** A responsável pelo produto aprovou em 31/12/2026 os quadros e textos de
> [figma.md](figma.md). O cadastro continua desligado por enquanto.

## Problema

A [0097](../0097-ofertas-como-proposta-central/spec.md) tornou Ofertas a proposta central e a
[0098](../0098-ofertas-como-pagina-principal/spec.md) mudou a área logada. As páginas públicas ainda
vendem um monitor de preços: quem chega pela landing ou pela busca cola um link, espera alertas e
encontra outro produto depois de entrar.

## Comportamento esperado

**Landing.** Apresenta a descoberta de ofertas do Mercado Livre Brasil: encontrar, entender o que se
sabe sobre o preço e seguir para a loja. Não há campo de link, preço-alvo, alerta ou acompanhamento.
A ordem das seções, as âncoras, o robô e as regras de movimento e acessibilidade da 0050 permanecem.

**Ações.**

| Situação | Ver ofertas | Entrar / Já tenho conta |
|---|---|---|
| Com sessão | Ofertas | Ofertas |
| Sem sessão, cadastro ligado | Cadastro e, depois, Ofertas | Login e, depois, Ofertas |
| Sem sessão, cadastro desligado, em verificação ou com falha | Login e, depois, Ofertas | Login e, depois, Ofertas |

**Afirmações sobre preços.** A landing não nomeia uma fonte, não promete cobertura total, frequência de
atualização nem menor preço do mercado. Diz que cada oferta mostra origem e momento da observação, que
a comparação depende de observações do próprio BestPrice e que o preço final é o da loja. Todo produto,
preço ou conversa de exemplo é identificado como ilustrativo.

**Demais páginas públicas.** Login, cadastro, rodapés e página de endereço inexistente deixam de citar
monitoramento, acompanhamento ou alertas.

**Busca e compartilhamento.** Título, descrições, Open Graph e imagem social usam os textos de
[figma.md](figma.md). As regras técnicas da 0051 não mudam.

## Critérios de aceite

- [x] **AC01** — Os quadros desktop e mobile e os textos foram aprovados, com data e versão registradas, antes da primeira mudança de código.
- [x] **AC02** — Em 1440 e 390 px, seções e textos da landing são iguais aos quadros aprovados, na mesma ordem.
- [x] **AC03** — A landing não tem campo de texto nem oferece monitorar, acompanhar preço, preço-alvo, alerta ou aviso.
- [x] **AC04** — Cada ação leva ao destino da tabela "Ações" nas três situações. Concluir login ou cadastro a partir de "Ver ofertas" termina em Ofertas.
- [x] **AC05** — Nenhum texto público afirma origem na API oficial, consulta contínua, cobertura total ou menor preço do mercado, e cada bloco com produto, preço ou conversa de exemplo traz a identificação "ilustrativo" visível.
- [x] **AC06** — Login, cadastro, rodapés e a página de endereço inexistente não citam monitoramento, acompanhamento ou alertas.
- [x] **AC07** — Título, descrições de `/`, `/login` e `/cadastro`, Open Graph e texto alternativo da imagem são os aprovados. A imagem social tem 1200 × 630 px, até 300 KB, e não cita monitoramento.
- [x] **AC08** — Usar a landing não guarda link algum para o monitoramento.
- [x] **AC09** — Permanecem válidos: menu móvel, foco e teclado, movimento reduzido, alvos de 44 px, ausência de rolagem lateral em 320, 390, 768 e 1280 px e verificação automatizada WCAG 2.2 AA sem violações.
- [x] **AC10** — Cada referência visual alterada foi conferida em desktop e celular. As de outras telas não mudam.

## Fora de escopo

- Respostas do Assistente (#533) e remoção do monitoramento, inclusive de quem recebe o link pendente (#535).
- Mostrar ofertas reais na landing ou abrir Ofertas sem conta.
- Domínio próprio e promoção para Stage, que espera a #469 (0097, D3).
- Ligar o cadastro.

## Perguntas em aberto

- **Cadastro (respondida em 31/12/2026).** Continua desligado por enquanto. A landing funciona com ele
  ligado ou desligado.
- **Suposição:** o exemplo do Assistente deixa de mostrar preços da web, porque essa pesquisa fica
  desligada no plano gratuito.
- **Suposição:** a página de endereço inexistente entra aqui, conforme a pendência registrada na 0098.
- Quando a #469 definir a fonte, a resposta "De onde vêm os preços?" deve ser revista antes da promoção.
