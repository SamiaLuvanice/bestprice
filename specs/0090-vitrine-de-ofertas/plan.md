# Plano 0090 — Vitrine de ofertas

[Spec](spec.md) · [Tarefas](tasks.md) · [#466](https://github.com/SamiaLuvanice/bestprice/issues/466)

## Contrato

Nenhuma mudança. Consome `GET /api/discovery/v1/offers` e `/offers/{id}` da
[0089](../0089-api-lista-e-detalhe-de-ofertas/plan.md) pelo cliente já validado
`frontend/src/features/discovery/api.ts`.

| Rota da SPA | Conteúdo |
| --- | --- |
| `/app/ofertas?q&category&min_price&max_price&sort` | Lista. Mesmos nomes e valores da API; parâmetro inválido é ignorado |
| `/app/ofertas` com estado de histórico `view: 'filters'` | Filtros (o Figma usa a mesma rota) |
| `/app/ofertas/:id` | Detalhe. A consulta de origem vai no estado do histórico |

## Referência visual

Quadros da [0085](../0085-figma-jornada-de-ofertas/verification.md), versão `2435811645034021788`:
lista 356:862 e 356:995, filtros 356:1489 e 357:1820, lista filtrada 356:1116 e 357:1435, detalhes
356:1235, 356:1331, 356:1407, 357:647 e 357:1551, vencida 357:346 e 357:2049, carregando 357:730,
vazia 357:800, sem resultado 357:871, handoff 357:1014. Lidos no editor em 25/12/2026.

## Arquivos

Em `frontend/src/features/discovery/`:

- `OffersArea.tsx`: escolhe lista, filtros ou detalhe e guarda a última lista vista.
- `offersMemory.ts`: forma dessa memória e a regra que retira dela o que venceu.
- `OffersPage.tsx`: busca, atalhos de ordem, resultados e paginação.
- `OfferFilters.tsx`: formulário de filtros.
- `OfferDetailPage.tsx`: detalhe, vencimento e saída para a loja.
- `offerParts.tsx`: imagem, etiqueta do preço e cartão de estado, comuns às telas.
- `offerQuery.ts`: endereço da página ↔ consulta da API.
- `offerText.ts`: textos de situação, ordem, falha e o endereço reconhecido.
- `offers.css`: composição com os tokens existentes.

Alterados: `ResearchArea.tsx` (destino e rota), `returnTo.ts` (retorno do login), `lib/format.ts`
(dia, hora e fuso), `designsystem/README.md` e `docs/apps/frontend.md`.

## Decisões

1. **Filtros no endereço, com os nomes da API.** Recarregar, voltar e avançar funcionam sem código
   próprio. Descartado: estado em memória, que se perde ao recarregar.
2. **A última lista fica em uma referência do `OffersArea`**, que continua montado entre lista e
   detalhe e é recriado por conta (`key={user.id}`). Sair de Ofertas descarta. Descartado:
   `sessionStorage`, que sobreviveria à troca de conta, e biblioteca de cache, para um só caso.
3. **Cada consulta é uma montagem dos resultados** (`key` = consulta). A resposta antiga chega a um
   componente desmontado e é ignorada, sem comparar números de pedido.
4. **"Mostrar mais" em vez de páginas numeradas.** O cursor só avança e a API não informa total.
5. **Quem decide o vencimento é o servidor.** No fim da validade o detalhe consulta de novo; só o 410
   troca a tela. Descartado: comparar com o relógio do aparelho, que esconderia ofertas em vigor se
   estivesse adiantado. Com relógio adiantado, a nova consulta ocorre no máximo uma vez por minuto;
   com relógio atrasado, a cada cinco minutos. Ao voltar para a aba, o detalhe confere na hora. Falha
   de conferência antes do fim da validade não tira a oferta da tela; depois dele, tira.
   A lista guardada é a exceção: na volta, ela retira pelo relógio do aparelho o que venceu, para não
   mostrar preço vencido nem perder a posição com uma nova consulta.
6. **Destino reconhecido por fonte**, em uma lista curta no cliente, além do `https` que o cliente já
   exige. É a segunda barreira: a ingestão também valida.
7. **`<select>` nativo** nos filtros: teclado, leitor de tela e celular prontos.

## Riscos

- O quarto destino estreita a barra do celular. Conferir 320 px.
- O título recebe foco pelo `ResearchArea` a cada mudança de caminho. A restauração do foco no cartão
  precisa vencer essa regra; coberto por teste.
- Conferências visuais existentes contam os destinos do menu e podem mudar.
- Em Stage a página mostrará a vitrine desligada até a #471.
