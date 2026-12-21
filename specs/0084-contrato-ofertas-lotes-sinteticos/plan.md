# Plano 0084 — contrato v1 de descoberta

[Spec](spec.md) · [Tarefas](tasks.md) · [#460](https://github.com/SamiaLuvanice/bestprice/issues/460)

## Entrega e limites

Publicar exemplos JSON em `examples/v1/` ao lado deste plano. Os testes
em `backend/tests/` usam os mesmos arquivos que n8n e SPA poderão consumir.
Pydantic já está disponível e valida os documentos no pytest do CI. Manter
os modelos em testes evita publicar rotas ou embutir dados fictícios na aplicação.
Nenhuma mudança de banco, cliente, integração, workflow ou configuração real.

As rotas abaixo são propostas. O controle de descoberta começa desligado.
Somente o modo local de demonstração aceita e devolve a origem `synthetic`.
A autorização para esse modo vem do ambiente, nunca do corpo ou da consulta.
Modo real recusa a carga sintética e não lê seu conjunto. Desligar a descoberta
bloqueia escrita e leitura, sem afetar monitoramento, alertas ou notificações.
Nenhum link é acessado pelo servidor. Origem simulada não comprova preço oficial,
não se mistura ao histórico pessoal nem às referências web.

## Envio interno

`POST /api/internal/discovery/v1/batches` exige autorização de serviço
exclusiva, independente da sessão pessoal. Simular os resultados sem chave.
JSON UTF-8 com até 262144 bytes, inclusive espaços, e 1 a 100 entradas por lote.
Máximo de 30 requisições por minuto por serviço. São limites locais propostos
para conter custo de validação, sem inferir cotas comerciais.

Exemplo mínimo com uma entrada completa, na mesma forma de `batch-1.json` e
`batch-2.json`. Todos os campos são obrigatórios, inclusive os anuláveis.
Não aceitar campos extras.

```json
{
  "version": 1, "source": "synthetic", "run_id": "lote-minimo",
  "items": [{
    "external_id": "A", "campaign_id": "campanha-a",
    "catalog_id": "MLB1000", "listing_id": "MLB2000",
    "seller_id": "loja-1", "variant": "azul",
    "title": "Fone azul", "category": "Áudio", "image_url": null,
    "destination": "https://ofertas.invalid/a",
    "currency": "BRL", "price": "100.00", "reference_price": "150.00",
    "shipping": "excluded", "condition": "none", "available": true,
    "observed_at": "2027-01-15T10:00:00Z", "expires_at": "2027-01-15T12:00:00Z",
    "evidence": "third_party"
  }]
}
```

- Identificadores e variante são textos não vazios de até 64 caracteres,
  título até 200, categoria até 80 e endereços até 2048. Catálogo e publicação
  admitem nulo ou `MLB` seguido de dígitos. Vendedor e variante devem ser
  inequívocos. Usar `standard` somente para variante única confirmada.
- Uma unidade no marketplace MLB. Valores positivos com até dez dígitos
  inteiros e duas casas decimais, sem sinal, expoente ou zeros iniciais
  supérfluos. Preço e referência comercial podem ser nulos. Comparar com
  `Decimal` de string. Futura persistência em `NUMERIC(12,2)`. Datas UTC
  com precisão de segundo e `Z`. Fim exclusivo, nulo se desconhecido.
- Frete `excluded` ou `separate` fora do preço. `unknown` impede comparação.
  Condição `none`, `coupon`, `pix` ou `personal`. Os três últimos identificam
  o requisito a exibir. Imagem nula ou endereço fictício permitido.
  Destinos da simulação seguem exatamente `https://ofertas.invalid/<slug>`
  com slug ASCII alfanumérico ou hífen. Outros destinos são recusados por
  item. Não abrir nem reconstruir links curtos.
- A origem fornece a publicação independentemente da saída. Para exemplos
  da 0031 apenas, avaliar localmente o filtro de uma URL de catálogo elegível
  com o analisador já existente. Não inferir publicação de título, promoção,
  catálogo, link de saída ou IDs conflitantes.

## Resultado de processamento

`200` mesmo em sucesso parcial. Exemplo para a entrada acima, com contagens
apenas dos motivos presentes e resultados na ordem de envio, índice a partir de zero.

```json
{"version":1,"source":"synthetic","run_id":"lote-minimo","counts":{"first":1},
 "results":[{"index":0,"external_id":"A","reason":"first"}]}
```

1. A chave é origem e execução. Repetição do mesmo conteúdo JSON (ordem de
   propriedades irrelevante, ordem dos itens preservada), mesmo concorrente,
   devolve o resultado original uma vez por pedido sem novos efeitos.
   Conteúdo diferente com a mesma chave gera conflito. Reenvio às 10h05
   reutiliza exatamente `batch-1.json` e `result-1.json`.
2. Erro estrutural de versão, envelope ou esquema rejeita a carga inteira.
   Em entradas bem formadas, usar o primeiro motivo aplicável na ordem
   `invalid_destination`, `ambiguous_listing` (inclui catálogo igual à publicação),
   `unknown_validity`, `expired` (fim atingido), `unavailable`, `missing_price`,
   `unknown_shipping`. Recusar observação futura como `future`.
3. Identidade por origem, publicação, vendedor e variante. A campanha e o
   ID externo não particionam a série. Para a mesma identidade e instante,
   preferir valor incondicional, depois menor ID externo em ordem ASCII,
   depois primeira posição. Demais entradas são `duplicate`. Observação
   anterior à última aceita é `stale`, empate com instante já aceito em
   outro lote é `duplicate`. Lote parcial não invalida ausentes.
4. Preço condicionado é `conditional`, visível sem alimentar a série.
   Para preço livre, `first` inicia a série, `changed` acrescenta um preço
   diferente, `unchanged` só renova a observação. Referência comercial
   nunca entra nessa comparação. Ver `result-1.json` e `result-2.json`.

## Consulta com sessão BestPrice

- `GET /api/discovery/v1/offers` aceita `q` (trecho do título sem distinguir
  maiúsculas), `category` exata, `min_price` e `max_price` inclusivos,
  `sort` em `recent` (padrão, observação decrescente), `price_asc` ou
  `price_desc`, `limit` de 1 a 50 (padrão 20) e `cursor` opaco.
  Filtro ou ordem de preço exclui condicionadas. Desempatar sempre pelo
  `id` crescente. Cursor vincula a última chave, ordem e filtros.
  Exemplo às 10h30 com `?sort=price_asc&limit=2` dá A, B e cursor para C.
  O ensaio usa `99.90:B` para demonstrar a última chave. O cliente devolve
  o cursor intacto, sem interpretar seu conteúdo.
  Resposta 200 com `version`, `source`, `items`, `next_cursor` (nulo na última)
  e `empty_reason` nulo, `empty` sem ofertas ou `no_match` sem correspondência.
- `GET /api/discovery/v1/offers/{id}` retorna 200 com o mesmo objeto da lista.
  Cada objeto traz `version`, `source`, `id` estável da identidade (A a D
  na simulação), os campos da entrada vencedora exceto `external_id` e
  `campaign_id`, mais `comparable_price` e `previous_price` anuláveis.
  Após o lote 2, A traz `price` e `comparable_price` de `"80.00"`,
  `previous_price` de `"100.00"` e `reference_price` de `"150.00"`.
  D mantém `"90.00"` e `coupon`, com ambos os campos derivados nulos.
  Reavaliar validade no detalhe. B às 11h00 recebe 410 sem destino.

## Falhas e exemplos de fronteira

Corpo seguro `{"code":"invalid_field","field":"items.0.price","message":"Preço inválido."}`.
Campo nulo quando não se aplica. Não ecoar carga, URL, segredo ou erro interno.

| HTTP | Código e exemplo |
| --- | --- |
| 400 | `invalid_json` para JSON truncado |
| 401 | `unauthenticated` sem sessão na consulta ou autenticação de serviço ausente na entrada |
| 403 | `forbidden` sem permissão de serviço ou `synthetic_forbidden` em contexto real |
| 404 | `not_found` para ID inexistente |
| 409 | `run_conflict` se lote-1 for reenviado com outro preço |
| 410 | `expired` para B no fim da vigência |
| 413 | `payload_too_large` com 262145 bytes, aceitar 262144 |
| 422 | `invalid_field` para 101 itens, limite 51, valor numérico, moeda incompatível ou data sem fuso. Aceitar 100 itens e limite 50 |
| 422 | `unsupported_version` para versão 2, `invalid_cursor` para cursor incompatível, `invalid_range` para mínimo maior que máximo |
| 429 | `rate_limited` no pedido 31 da janela |
| 503 | `disabled` para descoberta desligada ou `source_unavailable` para falha da origem |

## Verificação e riscos

Executar em `backend/` com dependências já instaladas
`uv run --offline --no-sync pytest -q tests/test_discovery_contract.py`.
Ler [scenario.json](examples/v1/scenario.json) em ordem. Cada etapa aponta
para os arquivos de pedido e resposta pelo nome sem extensão. O último
instante apenas consulta a vigência. [list.json](examples/v1/list.json)
e [detail.json](examples/v1/detail.json) representam a lista geral e o
detalhe de D às 10h30. [errors.json](examples/v1/errors.json) relaciona
cada status ao corpo seguro de exemplo. Usar os pares de arquivos de cada
lote sem gerar novas chaves para o reenvio.

Modelos em testes e exemplos estáticos podem divergir das futuras rotas.
Conferir o esquema, recompor a sequência a partir dos lotes e confrontar as
respostas publicadas. Reutilizar os exemplos no aceite futuro dos serviços.
Amostras de limites podem ser construídas em memória para evitar arquivos
grandes. A validação desta etapa não prova persistência, segurança em
execução, concorrência, entrega de rede ou disponibilidade da fonte.
