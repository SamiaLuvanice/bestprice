---
numero: 0076
titulo: Limite de imagens SVG
tipo: melhoria
prioridade: P3
status: pronta
toca: [harness, docs]
depende_de: [0071]
issue: https://github.com/SamiaLuvanice/bestprice/issues/413
agente_sugerido: fullstack
---

# 0076 — Limite de imagens SVG

## Problema

SVGs grandes, inclusive com imagens incorporadas, escapam ao limite de 500 KB e aumentam o histórico do repositório. Isso afeta quem mantém o projeto.

## Comportamento esperado

SVGs seguem o mesmo limite e são verificados no hook e na verificação completa. Os protótipos existentes continuam disponíveis, com seus elementos visuais preservados. A mensagem indica alternativas aplicáveis a SVG.

## Critérios de aceite

- SVG consta na configuração, no filtro do hook e na lista de formatos da regra de evidência.
- SVG acima de 500 KB é rejeitado, inclusive com conteúdo raster incorporado; arquivos dentro do limite são aceitos.
- Os SVGs versionados acima do limite recebem destino definido e a verificação completa termina com sucesso.
- A mensagem para SVG indica uma alternativa aplicável, sem recomendar o otimizador raster para SVG.

## Fora de escopo

Reescrever o histórico Git ou ampliar o otimizador raster para SVG.

## Perguntas em aberto

Nenhuma. A issue define o escopo e a prioridade; a dependência 0071 está integrada.
