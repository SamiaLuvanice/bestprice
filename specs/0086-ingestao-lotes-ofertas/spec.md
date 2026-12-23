---
numero: 0086
titulo: Ingestão de lotes de ofertas com histórico preservado
tipo: feature
prioridade: P1
status: implementada
toca: [backend, contrato]
depende_de: [0013, 0067, 0084]
issue: https://github.com/SamiaLuvanice/bestprice/issues/462
agente_sugerido: backend
---

# 0086 — Ingestão de lotes de ofertas com histórico preservado

[Tarefa #462](https://github.com/SamiaLuvanice/bestprice/issues/462) ·
[Épico #458](https://github.com/SamiaLuvanice/bestprice/issues/458) · Etapa 04

## Problema

O contrato da [0084](../0084-contrato-ofertas-lotes-sinteticos/spec.md) diz como
um lote de ofertas deve ser enviado e o que cada entrada deve resultar, mas nada
no produto o recebe. Sem a recepção, o n8n, os indicadores de queda e a vitrine
não têm onde se apoiar.

Receber lotes sem cuidado cria dois riscos para a equipe e, adiante, para quem
consulta ofertas. Um reenvio, uma execução concorrente ou um lote fora de ordem
pode multiplicar a mesma oferta ou corromper o histórico. Um preço de terceiro
tratado como observação oficial pode contaminar o acompanhamento que a pessoa
já faz pelo link.

## Comportamento esperado

O BestPrice passa a aceitar, apenas por uma entrada interna protegida por
credencial de serviço, os lotes definidos na 0084. A entrada não é pública e
nunca consulta endereços informados pelo cliente. Com a descoberta desligada,
que é o estado inicial, nada é aceito nem gravado. A origem sintética só é
aceita em ambiente de demonstração controlado.

Cada lote recebe um resultado por entrada, na ordem de envio, e uma contagem por
motivo. As entradas válidas são guardadas mesmo que outras sejam recusadas.
O sistema distingue a execução, a oferta (publicação, vendedor e variante) e as
observações de preço comparável. Guarda a primeira observação e cada mudança de
preço, e mantém separados o instante da última consulta e o da última mudança.

Repetir um lote com a mesma chave devolve o resultado original sem novos
efeitos, inclusive quando duas requisições chegam ao mesmo tempo. Reutilizar a
chave com conteúdo diferente é um conflito que não altera nada. Uma observação
mais antiga que a já guardada não sobrescreve a mais recente. Uma ausência em
lote incompleto nunca apaga uma oferta válida.

Ofertas com cupom, Pix ou benefício pessoal ficam guardadas com a condição, sem
alimentar a série comparável. Uma oferta que vence deixa de estar vigente, mas
nada em seu vencimento toca os acompanhamentos, alertas ou notificações das
pessoas. Ofertas vencidas há mais que o prazo de retenção são removidas com as
suas observações. A ingestão não cria vínculos de usuários, preços oficiais,
alertas nem notificações.

Esta etapa não cria consulta de lista ou detalhe, agendamento, interface nem
conexão com fonte real.

## Critérios de aceite

A rota, os limites, os motivos, a ordem de recusa, o desempate e os corpos de
erro da [0084](../0084-contrato-ofertas-lotes-sinteticos/plan.md) são
vinculantes: `POST /api/internal/discovery/v1/batches`, `200` mesmo em sucesso
parcial. Os exemplos de [`examples/v1`](../0084-contrato-ofertas-lotes-sinteticos/examples/v1/)
são o cenário de referência. Como lista e detalhe estão fora desta etapa, o
estado é conferido por consulta direta ao banco de teste PostgreSQL isolado, com relógio
fixo. "Vigente" significa fim exclusivo maior que o instante de recebimento do
lote, que também é o relógio de `expired` e `future`. Casos que os exemplos não
trazem (Pix, benefício pessoal, frete desconhecido, observação futura) são
construídos em memória pelos testes, com o resultado esperado enumerado.

- [x] **AC01** — Enviar `batch-1.json` às 10h00 devolve exatamente `result-1.json`. Às 10h30, `batch-2.json` devolve `result-2.json`. O estado final tem A, B, C e D guardadas, três comparáveis e uma condicionada, quatro registros de preço comparável (três iniciais e uma mudança) e nenhum para D.
- [x] **AC02** — Reenviar `batch-1.json` às 10h05 com a mesma chave devolve o resultado original sem criar, alterar ou renovar nada. A mesma chave com outro conteúdo devolve 409 `run_conflict` sem efeito. Duas requisições simultâneas com a mesma chave deixam uma só execução e devolvem o mesmo resultado. Se a primeira falha na gravação, nada fica registrado e a segunda é processada normalmente.
- [x] **AC03** — Dois lotes simultâneos com chaves diferentes e a mesma publicação, vendedor e variante deixam uma só oferta e nenhum erro de integridade. Com o mesmo instante e preço, há exatamente um `first` e um `duplicate`. Com instantes diferentes, a oferta atual reflete o mais recente e a série não tem repetição nem ordem invertida. As razões podem variar com a ordem de chegada.
- [x] **AC04** — Uma nova observação com o mesmo preço atualiza a oferta atual e o instante da última consulta e não grava histórico nem desloca a última mudança. Um preço diferente grava uma mudança e desloca a última mudança. Uma observação mais antiga que a guardada resulta em `stale` e não altera a oferta atual nem o histórico. Um instante já aceito resulta em `duplicate`. Uma observação com condição posterior à comparável torna a oferta atual condicionada sem apagar a série.
- [x] **AC05** — Falha parcial por recusas de negócio: as entradas válidas ficam guardadas e as contagens por motivo reconciliam com os resultados por entrada, sem dupla contagem. Um novo lote com chave diferente que reenvia o lote inteiro devolve as aceitas como `duplicate` e não duplica nada. Entradas recusadas posteriormente (indisponível, vencida, sem preço, frete desconhecido) não alteram a oferta existente. Falha de gravação no meio do lote devolve 503 `source_unavailable`, não registra a execução nem entrada alguma, e o reenvio com a mesma chave é processado.
- [x] **AC06** — Preço ausente, indisponível, vencida, frete desconhecido, anúncio ambíguo, cupom, Pix e benefício pessoal não geram registro na série comparável. Moeda incompatível ou campo inválido rejeita o lote com 422 `invalid_field` e o campo, sem efeito, e a mesma chave pode ser usada de novo com o lote corrigido. A ausência de B e D no lote 2 não as apaga.
- [x] **AC07** — Às 11h00 a oferta B está fora da vigência e A, C e D seguem vigentes. A expiração não altera acompanhamentos, histórico oficial, alertas, notificações nem vínculos de usuários, que têm contagens e conteúdo idênticos antes e depois. A limpeza periódica já existente remove as ofertas vencidas há mais que o prazo de retenção (o limite é inclusivo: `fim <= agora - prazo`), as observações delas e as execuções recebidas há mais que o prazo, e preserva o restante.
- [x] **AC08** — Em todos os casos abaixo nenhuma execução, oferta ou observação é gravada. Os recusados antes do limite (desligada, 401, 403) também não consomem o limite de pedidos. Um pedido autenticado recusado depois dele (tamanho, JSON, esquema, origem) consome uma unidade, para o limite proteger o custo de validar. A ordem é: descoberta desligada (503 `disabled`), sem credencial de serviço (401), credencial que não confere ou sessão de usuário sem a credencial de serviço (403), limite de pedidos (429), tamanho, JSON e esquema, origem sintética fora da demonstração (403 `synthetic_forbidden`). Descoberta ligada sem credencial de serviço configurada impede a API de iniciar. Só pedidos autenticados consomem o limite.
- [x] **AC09** — Limites: 262144 bytes são aceitos e 262145 recusados com 413 antes da leitura do JSON, também sem `Content-Length`. 100 itens são aceitos e 0 ou 101 recusados com 422. O 31º pedido na janela deslizante de um minuto recebe 429 com `Retry-After`. JSON truncado devolve 400, versão 2 devolve 422 `unsupported_version`, `source` diferente de `synthetic`, campo extra, preço numérico e instante sem fuso devolvem 422 `invalid_field` com o campo.
- [x] **AC10** — As migrações sobem em banco vazio e em banco com dados dos módulos existentes, sem alterá-los. Reverter remove só as estruturas novas. Valores monetários em `NUMERIC(12,2)`, instantes em `timestamptz`. As tabelas novas têm segurança por linha habilitada, sem política, como as demais, o que o teste de RLS existente comprova.
- [x] **AC11** — Com valores sentinela na credencial, na carga e nos destinos, o log completo de lotes aceitos e de pedidos recusados por 401, 403, 429 ou 422 não contém nenhum deles. Cada lote processado registra identificador da execução, origem e contagens. O corpo de erro não contém segredo nem detalhe interno.

## Fora de escopo

Lista e detalhe da vitrine (#465), cálculo de quedas e mínimos (#464), fluxo
do n8n e agendamento (#463), interface (#466), favoritos, IA e a integração com
a fonte real (#469, bloqueada pela decisão da 0083). Nenhuma consulta de URL
informada pelo cliente. Nenhum endpoint público de importação. Novas
notificações e canais seguem em espera.

## Perguntas em aberto

- Retenção: a 0083 não fixa prazo para dados reais, que seguem bloqueados.
  Assume-se, só para a origem sintética, 7 dias, por configuração. O prazo da
  fonte real será definido na #469.
- Falha de gravação usa o 503 `source_unavailable` do contrato, a única falha
  503 além de `disabled`.
- Reprocessamento seguro de recusas é um novo lote com outra chave. A mesma
  chave com conteúdo diferente, depois de uma execução registrada, é conflito.
  Uma chave recusada por erro estrutural não foi registrada e pode ser reusada.
- A dependência da [0067](../0067-prontidao-alertas-operacionais/spec.md)
  vem da checagem de prontidão, que confere as migrações aplicadas. A nova
  migração não pode deixar o ambiente local em estado não pronto, e o teste de
  prontidão existente continua verde.

[Plano](plan.md) · [Tarefas](tasks.md)
