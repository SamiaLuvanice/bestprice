---
numero: 0066
titulo: Dashboard com leitura limitada no banco
tipo: melhoria
prioridade: P2
status: implementada
toca: [backend]
depende_de: [0013, 0065]
issue: https://github.com/SamiaLuvanice/bestprice/issues/365
---

# 0066 — Dashboard com leitura limitada no banco

Issue: https://github.com/SamiaLuvanice/bestprice/issues/365

## Problema e público

Afeta toda pessoa que abre o dashboard (`GET /api/dashboard`) e as telas que mostram cartões de
monitoramento. Depois da spec 0065, o dashboard usa um número fixo de consultas e não traz
histórico nem eventos inteiros à aplicação. O volume lido **dentro do PostgreSQL**, porém, ainda
cresce com o tempo de uso (achado 3 da revisão independente da spec 0065):

- **Atualizações recentes:** para mostrar 20 eventos, o banco percorre todos os eventos de todos os
  vínculos ativos desde o `active_since` de cada um e só então ordena e corta.
- **Mínimo e máximo dos cartões:** para cada produto da página, o banco agrega todo o histórico de
  preços.

Quanto mais monitoramentos e mudanças de preço a pessoa acumula, mais lento o dashboard fica, mesmo
exibindo a mesma quantidade de informação.

Severidade: P2 — sem regressão funcional; custo cresce com o uso real.

## Resultado esperado

O dashboard e os cartões devolvem exatamente os mesmos dados de hoje, e o volume lido no banco para
montá-los é limitado pelo que é exibido (20 atualizações, cartões da página), não pelo tamanho do
histórico de preços ou de eventos.

A mudança só segue para implementação se a medição de linha de base mostrar custo relevante
(ver AC01). Se não mostrar, a spec é encerrada como `descartada`, com a medição registrada.

## Escopo

- Inclui: leitura de `recent_updates` em `GET /api/dashboard` e o cálculo de mínimo e máximo usado
  pelos cartões de monitoramento (o mesmo cálculo atende os demais endpoints que devolvem cartões),
  incluindo o preenchimento dos dados já existentes se a solução precisar de dado novo persistido.
- Não inclui: mudança de contrato REST, frontend, regras de negócio dos indicadores, oportunidades,
  paginação de `recent_updates`, o cálculo do preço anterior ou novas telas.

## Regras preservadas

Todas as regras das specs 0013 e 0065 continuam valendo, em especial:

- `recent_updates`: últimos 20 eventos dos vínculos ativos da pessoa, ocorridos desde o
  `active_since` de cada vínculo, mais recentes primeiro, desempate por ID.
- AC-020 (spec 0013): histórico `100.00 → 80.00 → 90.00` produz atual `90.00`, anterior `80.00`,
  mínimo `80.00`, máximo `100.00`, diferença `10.00` e variação `12.50`; paginar não altera
  extremos globais.
- Número de consultas de `GET /api/dashboard` não cresce com a quantidade de monitoramentos
  (AC02 da spec 0065).

## Critérios de aceite

- [x] **AC01 — Linha de base medida:** com volume representativo no PostgreSQL (ao menos 100
  vínculos ativos de uma pessoa, milhares de eventos e milhares de registros de histórico), os
  planos `EXPLAIN (ANALYZE, BUFFERS)` das consultas de `recent_updates` e de mínimo/máximo estão
  registrados em `verification.md`, com linhas lidas, buffers e tempo, antes de qualquer mudança;
  o registro conclui se o custo é relevante e, portanto, se a spec segue.
- [x] **AC02 — Feed limitado:** com o mesmo volume, a leitura de `recent_updates` no banco não
  percorre mais que 20 eventos por vínculo ativo (evidência em `EXPLAIN (ANALYZE, BUFFERS)` depois
  da mudança), e o resultado é idêntico ao atual: mesma ordem, limite global de 20, eventos
  anteriores ao `active_since`, de vínculos inativos e de outra pessoa continuam fora.
- [x] **AC03 — Extremos sem varrer o histórico:** com o mesmo volume, mínimo e máximo dos cartões
  são obtidos sem agregar o histórico de preços dos produtos (evidência em `EXPLAIN (ANALYZE,
  BUFFERS)` depois da mudança), com os mesmos valores de hoje, incluindo o caso AC-020.
- [x] **AC04 — Extremos sempre corretos:** depois de novas capturas de preço (alta acima do máximo,
  queda abaixo do mínimo, preço repetido, primeira captura de um produto novo), mínimo e máximo
  continuam iguais aos calculados sobre todo o histórico; produtos que já tinham histórico antes da
  mudança exibem os mesmos extremos de antes.
- [x] **AC05 — Comparativo registrado:** `verification.md` traz a medição de AC01 e a de depois
  lado a lado, mostrando redução das linhas lidas/buffers nas duas leituras.
- [x] **AC06 — Contrato e consultas estáveis:** o JSON de `GET /api/dashboard` e dos demais
  endpoints que devolvem cartões não muda; o número de consultas do dashboard continua o mesmo para
  3 e 25 monitoramentos; sem sessão a resposta continua `401`.
- [x] **AC07 — Testes nos dois bancos:** a suíte do backend fica verde em SQLite e PostgreSQL; se
  alguma solução depender de recurso só do PostgreSQL, o teste que a cobre roda na integração com
  PostgreSQL.

## Dependências

Specs 0013 (regras do dashboard e AC-020) e 0065 (consultas limitadas, achado 3). Pode exigir
migração de banco se a solução persistir dado novo; nesse caso a migração preenche os produtos
existentes.
