# 0098 — Plano

[Spec](spec.md) · [Quadros do Figma](figma.md) · só frontend, sem mudança de contrato, dependência ou dados

## Arquivos

| Arquivo em `frontend/src` | Mudança |
|---|---|
| `navigation/returnTo.ts` | Constante do destino padrão. A lista de destinos válidos não muda. |
| `App.tsx` | Usar a constante nos quatro pontos que hoje fixam `/app/dashboard`. |
| `landing/destinations.ts` | Ação de entrar, com sessão, leva ao destino padrão. A ação de monitorar fica para a #532. |
| `features/research/ResearchArea.tsx` | Ordem do menu, destino e nome da marca, cartão do Dashboard e página inexistente. |
| `features/discovery/offerParts.tsx`, `offerText.ts`, `OffersPage.tsx` | A ação de monitorar vira a do Assistente, também no tipo da falha. |
| `features/discovery/SavedOffersPage.tsx` | Texto de cabeçalho. |

## Decisões

- **Constante única para o destino padrão.** O endereço está repetido em quatro pontos do `App.tsx`. A
  alternativa de trocar cada um manteria o risco de divergirem.
- **Título da área sem item de menu.** O título da página vem da lista do menu, com "Dashboard" como
  reserva. Ao tirar Monitoramento, essa tela passaria a se chamar "Dashboard". O nome dela precisa vir
  de uma regra separada, como já ocorre com o Comparador (AC09).
- **Sem redirecionar o monitoramento.** Mantém a mudança reversível; o redirecionamento é da #535.

## Sequência

1. Destinos (AC01 a AC03): testes de login, cadastro, sessão existente, `/app` e destino válido ou inválido.
2. Navegação (AC04, AC05, AC09 e AC10): testes de ordem, marca, título e acesso direto.
3. Estados (AC06 a AC08): testes com ofertas, vazio, `503`, fonte indisponível e rede.
4. Visual (AC11): atualizar de propósito só as referências afetadas e comparar com o Figma em 1440 e 390 px.
5. Portões do frontend, detector da skill `impeccable`, revisão independente, QA e documentação.

Testes existentes que mudam por decisão desta spec: `App.test.tsx`, `App.wake.test.tsx`,
`navigation/routes.test.tsx`, `research.test.tsx`, `features/discovery/offers.list.test.tsx`,
`landing/LandingPage.test.tsx` e, nos visuais, `assistant.spec.ts` e `landing.spec.ts`. A lista é uma
estimativa pela busca dos endereços e textos antigos.

## Riscos e reversão

- **Promoção:** integrar a #531 inicia a espera de Stage pela #469 (0097, D3). Promover antes o que for necessário lá.
- **Reversão:** reverter o PR restaura menu e destinos. Nenhum dado é afetado.
