---
numero: 0084
titulo: Contrato de ofertas e lotes sintéticos do Mercado Livre Brasil
tipo: feature
prioridade: P1
status: implementada
toca: [contrato]
depende_de: [0013, 0031]
issue: https://github.com/SamiaLuvanice/bestprice/issues/460
agente_sugerido: fullstack
---

# 0084 — Contrato de ofertas e lotes sintéticos do Mercado Livre Brasil

[Tarefa #460](https://github.com/SamiaLuvanice/bestprice/issues/460) ·
[Épico #458](https://github.com/SamiaLuvanice/bestprice/issues/458) · Etapa 02

## Problema

Quem procura ofertas precisa saber a qual anúncio um valor se refere, em
que condições pode comprá-lo e se o BestPrice já observou outro preço.
Duas campanhas do mesmo anúncio podem sugerir uma queda inexistente.
Um preço de catálogo pode até pertencer a outro vendedor.

A equipe de backend, n8n e interface precisa testar essas distinções com os
mesmos dados e prever o resultado de cada execução. A [decisão da 0083](../0083-viabilidade-fonte-ofertas/fontes.md)
libera apenas dados fictícios. O contrato pode avançar sem resposta comercial.

## Comportamento esperado

O contrato de descoberta descreve o envio interno de um lote, o resultado
por entrada e a consulta autenticada de lista e detalhe. Os três consumidores
compartilham exemplos versionados em português, com relógio fixo, origem
simulada explícita e resultados esperados. A demonstração fica isolada da
vitrine real. Nenhuma dessas operações é ativada nesta etapa.

Quem consulta a demonstração vê uma oferta por anúncio e variante, com
vendedor, procedência, preço anunciado, condição, momento da observação
e validade. Uma oferta com cupom, Pix ou benefício aparece com a restrição
explícita. Fica fora das faixas e ordenações por preço comparável, da série
comparável, das quedas e dos mínimos. Uma oferta sem publicação inequívoca
fica fora da vitrine e recebe o motivo de identificação ambígua no lote.

A referência comercial “de” pertence à fonte. O preço anterior observado é o
último valor comparável diferente observado na descoberta para o mesmo
contexto. Na primeira observação, mesmo com referência comercial, não há
anterior, queda ou recorde. A descoberta simula uma oferta de terceiro.
O acompanhamento oficial por URL da [0013](../0013-monitoramento-mercado-livre-brasil/spec.md)
e a referência web não verificada da [0047](../0047-chat-pesquisa-precos-web-gemini/spec.md)
mantêm suas próprias evidências. Confirmação de estoque não confirma preço,
conforme a [0081](../0081-avisos-de-preco/spec.md).

### Cenário de referência

Os horários abaixo são de **15/01/2027 em UTC**. O cenário começa vazio.
As letras identificam exemplos fictícios. Cada entrada tem um só resultado
principal, inclusive quando não chega à lista.

| Lote 1 às 10h00 | Entradas | Resultado esperado |
| --- | ---: | --- |
| A e B, mesmo modelo e vendedor, variantes distintas da mesma publicação | 2 | Duas ofertas comparáveis. A custa R$ 100,00 e tem referência comercial de R$ 150,00. B custa R$ 99,90 e vence às 11h00. |
| C, mesmo produto de catálogo de A, outro vendedor e outra publicação | 1 | Uma oferta comparável independente a R$ 99,90, empatada com B. |
| Segunda campanha de A com mesmo contexto, instante e preço | 1 | Uma duplicata, sem segunda observação. |
| D, outra publicação, R$ 90,00 com cupom | 1 | Uma oferta visível somente com a condição. |
| Apenas catálogo e apenas link curto, ambos com destino permitido | 2 | Duas identificações ambíguas. |
| Campanha já vencida e campanha de validade desconhecida | 2 | Uma vencida e uma sem validade comprovada. |
| Item indisponível e outro sem preço | 2 | Um indisponível e um sem preço. |
| Destino fora dos permitidos | 1 | Um destino recusado, sem acesso ao endereço. |

| Momento | Resultado da execução ou consulta | Visíveis | Comparáveis |
| --- | --- | ---: | ---: |
| 10h00 · lote 1 | 12 entradas, 3 primeiras observações comparáveis, 1 condicionada, 1 duplicata e 7 recusas pelos motivos acima | A, B, C, D | 3 |
| 10h05 · reenvio idêntico do lote 1 | Mesmas contagens originais, nenhuma nova observação e nenhuma renovação de horário | A, B, C, D | 3 |
| 10h30 · lote 2 parcial | 2 entradas. A passa a R$ 80,00, com anterior de R$ 100,00. C mantém o valor e atualiza só a conferência. Uma mudança no total. | A, C, B, D | 3 |
| 11h00 · consulta sem nova carga | B expira exatamente no limite. A e C seguem comparáveis e D segue condicionada. | A, C, D | 2 |

A, C e D continuam vigentes até depois das 11h00. A ausência de B e D
no lote parcial não as retira. Ao final há quatro registros de preço
comparável no cenário, três iniciais e uma mudança. A expiração retira B
da lista vigente e impede a abertura como promoção ativa no detalhe.

## Critérios de aceite

Na #460, AC06, AC08 e AC11 são demonstrados pelos exemplos de contrato e
pela conferência das alterações. Concorrência, autorização e isolamento em
execução serão verificados nas etapas que implementarem os serviços.

- [ ] **AC01** — Os exemplos distinguem versão, execução, origem sintética, identificação externa da oferta, campanha, produto de catálogo, publicação MLB quando comprovada, vendedor e variante. Incluem título, categoria, imagem opcional, destino permitido, moeda, valores, frete, condições, disponibilidade, observação, validade e tipo de evidência. Um exemplo sem imagem continua válido.
- [ ] **AC02** — Duas campanhas equivalentes de A produzem uma oferta. B e C ficam separadas. Conforme a [0031](../0031-link-catalogo-publicacao/spec.md), um filtro elegível com uma única publicação, mesmo repetida, distingue o anúncio do catálogo. IDs conflitantes, catálogo isolado ou link curto isolado não confirmam publicação. O link de saída permitido é preservado sem seguir, expandir ou reconstruir o destino.
- [ ] **AC03** — Os valores da API são strings decimais em BRL, com centavos preservados em cálculos e eventual armazenamento. Os instantes usam ISO 8601 em UTC com `Z`. Preço ausente permanece desconhecido, nunca zero. Só é comparável o valor unitário positivo, incondicional, do canal marketplace MLB, disponível, vigente e de identidade inequívoca, com frete separado ou explicitamente excluído. Frete desconhecido não significa gratuidade.
- [ ] **AC04** — A primeira leitura de A distingue R$ 100,00 anunciados, R$ 150,00 de referência e anterior ausente. Após o lote 2, o anterior é R$ 100,00. D aparece na consulta geral e no detalhe com o cupom explícito e sem valor comparável. Às 10h30, tanto a faixa de R$ 80,00 a R$ 100,00 quanto a ordenação por preço comparável retornam apenas A, B e C. A mesma exclusão vale para Pix e benefício pessoal.
- [ ] **AC05** — Partindo do estado vazio, outra pessoa reproduz as duas tabelas, inclusive o instante da expiração. O resultado de cada lote identifica a execução e cada entrada, conserva os itens válidos diante de falha parcial e reconcilia totais e motivos sem dupla contagem.
- [ ] **AC06** — Reenvios idênticos com a mesma chave, inclusive simultâneos, representam uma única execução. A mesma chave com conteúdo diferente gera conflito sem efeito. Uma observação atrasada não substitui a mais recente. Repetir preço em nova conferência não desloca a última mudança.
- [ ] **AC07** — O contrato fixa versão aceita, limites numéricos de tamanho do lote, da carga e da página, ordem padrão e desempate estável. Há exemplos no limite e acima dele, versão incompatível, lote malformado sem efeito, falha por item e excesso de requisições. Cada erro identifica motivo e, quando aplicável, campo, sem revelar segredos ou dados brutos da fonte.
- [ ] **AC08** — A entrada exige permissão de serviço e a leitura exige sessão BestPrice. Os exemplos distinguem acesso ausente, permissão insuficiente, recurso desligado e origem indisponível. Com descoberta desligada, não se aceita carga nem se exibem ofertas. Um contexto real não aceita nem retorna execuções fictícias.
- [ ] **AC09** — Com relógio e dados fixos, percorrer a lista por cursor retorna cada elegível uma vez, inclusive em empates. Há exemplos de lista e detalhe coerentes, busca sem correspondência, vitrine vazia, filtro incompatível, cursor inválido, oferta inexistente e oferta que vence entre lista e detalhe. Falha da origem não produz sucesso vazio.
- [ ] **AC10** — A validação automática dos exemplos versionados de entrada, processamento, consulta e erros roda sem rede, credenciais ou relógio real. Exemplos válidos passam no esquema, inclusive recusas de negócio bem formadas. Casos inválidos falham nos campos previstos, incluindo valor numérico em vez de string, moeda incompatível e instante sem fuso.
- [ ] **AC11** — Nenhuma resposta trata preço de terceiro como oficial ou referência web como observação. O cenário deixa inalterados vínculos pessoais, histórico oficial, alertas e notificações. A entrada por URL permanece disponível nas mesmas condições.

## Fora de escopo

A #460 entrega contrato, exemplos e sua validação. Ficam para outras etapas
a ingestão persistente, rotas em execução, agendamento, cálculo de indicadores,
design, interface, favoritos e demonstração integrada. Novas notificações e
canais seguem em espera.

Sem coleta real, scraping, chamadas a parceiros, gasto, IA, habilitação de
credenciais, novo marketplace ou abstração de fornecedores. A [0083](../0083-viabilidade-fonte-ofertas/spec.md)
não altera a exclusividade da 0013. A integração #469 e a homologação #471
continuam bloqueadas.

## Perguntas em aberto

Sem dúvida impeditiva para a revisão. Para o cenário, assume-se que itens
sem preço, indisponíveis ou sem validade comprovada aparecem apenas no
resultado do processamento. Os horários, valores e quantidades são escolhas
de teste, sem compromisso de cadência ou volume comercial.

[Prompt do implementador](prompt-implementador.md)
