# Plano 0091 — Favoritos privados de ofertas

[Spec](spec.md) · [Tarefas](tasks.md) · [#467](https://github.com/SamiaLuvanice/bestprice/issues/467)

## Contrato

Estende a [0089](../0089-api-lista-e-detalhe-de-ofertas/plan.md): mesma sessão por cookie, mesmo erro
plano `{code, field, message}` e `Cache-Control: private, no-store`. Exemplos em
[examples/v1](examples/v1): `list.json` e `detail.json` (10h30, com A salva) e `favorites.json` (11h00).

| Rota | Sucesso | Erros |
| --- | --- | --- |
| `GET /api/discovery/v1/offers` e `/offers/{id}` | Cada oferta ganha `favorite` (booleano da conta da sessão) | Os da 0089 |
| `PUT /api/discovery/v1/favorites/{offer_id}` | 204, também se já estava salva | 401, 503 `disabled`, 404 `not_found`, 410 `expired` |
| `DELETE /api/discovery/v1/favorites/{offer_id}` | 204, também se não estava salva | 401, 404 só para identificador malformado |
| `GET /api/discovery/v1/favorites?limit&cursor` | 200 | 401, 422 `invalid_field` e `invalid_cursor` |

Todas respondem 503 `source_unavailable` se o banco falhar. `PUT` e `DELETE` não têm corpo.

**Lista de favoritos:** `version`, `items` e `next_cursor`. `limit` de 1 a 50, padrão 20. Ordem por
`saved_at` decrescente, desempate por `offer_id`. Cada item tem `offer_id`, `saved_at` e:

| `status` | `offer` |
| --- | --- |
| `active` | O objeto completo da lista de ofertas |
| `expired` | Só `source`, `title`, `seller_id`, `variant`, `category`, `image_url` e `expires_at` |
| `unavailable` | Nulo |

## Dados

Migração `20261225offerfavorites`: tabela `offer_favorites` com `user_id` (FK para `users`),
`offer_id` (sem FK) e `saved_at` (`timestamptz`), chave primária `(user_id, offer_id)`, RLS habilitada
sem política. Reverter apaga a tabela e os favoritos.

## Arquivos

- `backend/app/discovery/favorite_models.py`: tabela.
- `backend/app/discovery/favorite_queries.py`: SQL, sempre filtrado pela conta.
- `backend/app/discovery/favorite_service.py`: regras de salvar e situação de cada favorito.
- `backend/app/discovery/favorite_routes.py`: rotas.
- `offer_schemas.py`, `offer_service.py`, `offer_routes.py`: campo `favorite` e partes reaproveitadas.
- `backend/app/products/pagination.py`: cursor com data que não cabe em UTC passa de erro 500 a 422. Vale também
  para produtos, histórico e notificações, que usam o mesmo cursor.
- `frontend/src/features/discovery/useFavorites.ts`: estado confirmado, envio e anúncio.
- `frontend/src/features/discovery/FavoriteButton.tsx`: coração do cartão e bloco do detalhe.
- `frontend/src/features/discovery/SavedOffersPage.tsx`: Salvas, em `/app/ofertas/salvas`.
- `frontend/src/features/discovery/OfferCard.tsx`: cartão em vigor, comum à vitrine e a Salvas.
- `api.ts`, `OffersArea.tsx`, `OffersPage.tsx`, `OfferDetailPage.tsx`, `offersMemory.ts`, `offerText.ts`,
  `offers.css` e `ResearchArea.tsx`, que guarda o estado.

## Decisões

1. **O favorito referencia a oferta pelo identificador interno, sem chave estrangeira.** A oferta é
   apagada pela retenção, e o favorito precisa sobreviver sem nenhum dado dela. Com `CASCADE` ele
   sumiria sem a pessoa pedir; com `SET NULL` perderia a unicidade; nos dois casos a limpeza de
   ofertas escreveria em dados pessoais. O favorito sem oferta é um estado previsto, não corrupção.
2. **Chave primária `(user_id, offer_id)` com `ON CONFLICT DO NOTHING`.** A unicidade é do banco, então
   vale para pedidos simultâneos, sem lock.
3. **`favorite` entra na própria oferta**, com uma consulta por página. Descartado: a tela pedir a
   lista de favoritos à parte, que traria mais um estado de carga e falha e exigiria percorrer páginas.
4. **Listar e remover não dependem da vitrine ligada.** É o que permite limpar referências depois de
   uma revogação. Sem fonte liberada, tudo sai como `unavailable`.
5. **204 também quando nada mudou**, com a mesma resposta exista ou não o favorito, inclusive de outra conta.
6. **Um só estado de favoritos por visita, no `ResearchArea`.** Lista, detalhe e Salvas leem dele, então
   um envio que termina depois da troca de tela, mesmo fora de Ofertas, aparece na tela certa. Cada mudança e cada consulta
   recebem um número de ordem: a resposta de uma consulta iniciada antes da confirmação não a desfaz.
   O estado é recriado por conta (`key={user.id}`).
7. **Sem marcação otimista.** A tela muda depois do 204. O envio é curto, e a Issue pede que falha
   nunca pareça confirmação.
8. **Salvas é rota própria**, e não filtro da lista: ela mostra vencidas e indisponíveis, que a vitrine
   nunca mostra. `salvas` não colide com o detalhe, cujo identificador é UUID.

## Riscos

- `favorite` é obrigatório no cliente novo. SPA nova com API antiga recusaria a lista. As duas são
  publicadas juntas, e a vitrine está desligada nos ambientes publicados.
- O cartão inteiro é a área de clique do link. O coração precisa ficar acima dela, sem abrir a oferta.
- A barra da vitrine ganha um quarto botão. Conferir 320 px.
