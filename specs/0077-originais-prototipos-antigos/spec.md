---
numero: 0077
titulo: Originais dos protótipos antigos
tipo: melhoria
prioridade: P3
status: pronta
toca: [designsystem, docs]
depende_de: []
issue: https://github.com/SamiaLuvanice/bestprice/issues/429
agente_sugerido: qa
---

# 0077 — Originais dos protótipos antigos

## Problema

Três originais PNG separados dos protótipos de 2026 não são usados pela aplicação e ocupam espaço no checkout, embora os protótipos preservem versões das artes.

## Comportamento esperado

Remover os três originais separados e manter os protótipos e a arte do login atual disponíveis. A documentação deve refletir o destino das imagens.

## Critérios de aceite

- Os três originais separados da pessoa, do celular e do login não estão no checkout, e os SVGs não apontam para eles.
- Os protótipos de landing e login mantêm suas imagens; a arte do login atual continua presente.
- A documentação não aponta para os originais removidos.

## Fora de escopo

Remover outras imagens, alterar a aplicação ou reescrever o histórico Git.

## Perguntas em aberto

Nenhuma. O PR #428 altera o mesmo README e deve ser conciliado na integração.
