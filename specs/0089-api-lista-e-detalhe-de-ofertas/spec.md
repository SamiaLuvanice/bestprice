---
numero: 0089
titulo: Lista paginada e detalhe de ofertas para a pessoa autenticada
tipo: feature
prioridade: P1
status: implementada
toca: [backend, frontend, contrato]
depende_de: [0060, 0084, 0086, 0087, 0088]
issue: https://github.com/SamiaLuvanice/bestprice/issues/465
agente_sugerido: fullstack
---

# 0089 — Lista paginada e detalhe de ofertas

[Tarefa #465](https://github.com/SamiaLuvanice/bestprice/issues/465) ·
[Épico #458](https://github.com/SamiaLuvanice/bestprice/issues/458) · Etapa 07

## Problema

O BestPrice já guarda ofertas ([0086](../0086-ingestao-lotes-ofertas/spec.md)) e sabe dizer se o
preço caiu ([0088](../0088-quedas-e-minimos-observados/spec.md)), mas ninguém consegue consultar
isso. A tela da vitrine (#466) precisa de uma leitura estável, que não consulte o parceiro a cada
visita e que respeite o que cada fonte permite mostrar.

## Comportamento esperado

Quem tem sessão no BestPrice lista as ofertas em vigor, busca por trecho do título, filtra por
categoria e faixa de preço, escolhe a ordem e avança por páginas. Cada oferta traz os fatos da
fonte, a origem, quando foi observada, até quando vale e a avaliação da 0088 com os motivos. O
detalhe acrescenta os preços observados, quando a fonte permite histórico.

**Ordens.** Mais recentes (padrão), menor preço, maior preço e oportunidades. Oportunidades segue
a ordem da 0088 e só contém quedas comparáveis.

**Preço com condição.** Cupom, Pix e benefício pessoal aparecem na lista geral, com a condição
identificada. Ficam fora sempre que houver faixa de preço, ordem por preço ou oportunidades.

**Sem resultado e falha são coisas diferentes.** Não haver ofertas em vigor, nenhuma oferta atender
aos filtros, a fonte ter falhado e a vitrine estar desligada têm respostas próprias.

**Vencimento.** Uma oferta que vence entre a lista e o detalhe responde como expirada, sem preço
nem link.

## Critérios de aceite

- [x] **AC01** — Com sessão, a lista e o detalhe trazem os mesmos dados para a mesma oferta e coincidem com os exemplos publicados. Sem sessão, ou com sessão vencida, as duas respondem 401. Nenhuma resposta traz identificador externo, campanha, execução, credencial ou dado de outra pessoa.
- [x] **AC02** — Com relógio e dados parados, percorrer as páginas de cada ordem, com qualquer tamanho de página, devolve cada oferta elegível exatamente uma vez, inclusive em empates de preço, instante e percentual.
- [x] **AC03** — Cursor ilegível, com chave malformada, ou usado com outra ordem ou outros filtros, responde 422 `invalid_cursor`. Limite 50 é aceito; 0 e 51 respondem 422 `invalid_field`. Preço mínimo maior que o máximo responde 422 `invalid_range`. Parâmetro desconhecido ou malformado responde 422 com o nome do campo, sem repetir o valor.
- [x] **AC04** — No instante exato do fim da validade a oferta some da lista e o detalhe responde 410, sem preço nem link. Oferta inexistente ou identificador malformado responde 404.
- [x] **AC05** — Os limites da faixa de preço são inclusivos. Com faixa ou ordem por preço, oferta com condição não aparece nem é tratada como preço zero. Sem elas, aparece com a condição e o motivo.
- [x] **AC06** — A ordem de oportunidades é igual à da 0088 para os mesmos dados, inclusive em empates.
- [x] **AC07** — A busca ignora maiúsculas, inclusive em letras acentuadas, e trata `%` e `_` como texto comum.
- [x] **AC08** — Sem ofertas em vigor a resposta é `empty`; com ofertas mas nenhuma compatível, `no_match`. Sem ofertas em vigor e com a última coleta falhada ou interrompida, ou com o banco indisponível, 503 `source_unavailable`. Vitrine desligada, 503 `disabled`.
- [x] **AC09** — Em ambiente publicado (Stage ou Produção), dados fictícios guardados nunca aparecem, nem na lista nem no detalhe, mesmo com a demonstração ligada por engano.
- [x] **AC10** — Fonte sem direito a histórico não expõe preço anterior, mínimo, variação, cobertura nem preços observados. Quando há histórico, a cobertura acompanha os preços.
- [x] **AC11** — Consultar não grava nada nas ofertas nem nos dados pessoais, não inicia coleta nem usa IA. A quantidade de consultas ao banco é a mesma para página de 1 e de 50 ofertas e para volumes pequeno e maior.
- [x] **AC12** — O cliente da SPA aceita os exemplos publicados, traduz cada erro do contrato com código, campo e mensagem, e recusa resposta fora do contrato em vez de tratá-la como sucesso.

## Fora de escopo

Tela (#466), favoritos (#467), IA (#468), fonte real (#469), página pública, lista de categorias
disponíveis, contagem total e limite de consultas por pessoa.

## Perguntas em aberto

Suposições assumidas, sem dúvida impeditiva:

- A 0084 previa três ordens. A de oportunidades entra por decisão registrada na 0088.
- A avaliação é acrescentada ao objeto da 0084 sem alterar nem retirar campo. Ainda não há consumidor.
- Vitrine ligada sem nenhuma fonte liberada (hoje, qualquer ambiente publicado) responde `disabled`:
  não há falha temporária a informar. A #469 define a primeira fonte real.
- Se a última coleta falhou mas ainda há ofertas em vigor, elas são mostradas: cada uma informa
  quando foi observada.
- O cursor não é assinado: alterar a chave por outro valor bem formado só muda o ponto de leitura de
  dados que a pessoa já pode ver.
- Se uma oferta mudar de posição durante a navegação, pode reaparecer ou faltar. O AC02 vale para
  dados parados.
- O Figma (0085) tem filtro de categoria. De onde a tela tira as opções fica para a #466.

[Plano](plan.md) · [Tarefas](tasks.md) · [Verificação](verification.md)
