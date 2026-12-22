---
numero: 0083
titulo: Viabilidade de fontes de ofertas do Mercado Livre Brasil
tipo: feature
prioridade: P1
status: pronta
toca: [docs]
depende_de: [0013, 0031]
---

# 0083 — Viabilidade de fontes de ofertas do Mercado Livre Brasil

[Tarefa #459](https://github.com/SamiaLuvanice/bestprice/issues/459) ·
[Épico #458](https://github.com/SamiaLuvanice/bestprice/issues/458) · Etapa 01

## Problema

Quem ainda não conhece um anúncio precisa descobrir ofertas antes de poder
acompanhar o preço. Para recomendar uma oferta de terceiros, o BestPrice
precisa identificar a publicação correta, distinguir o preço disponível para
qualquer comprador e saber quais dados tem autorização para usar. Um preço
de catálogo ou com cupom atribuído ao anúncio errado falsearia o histórico.

A operação ainda não recebeu autorização escrita nem proposta comercial.
O acesso oficial a terceiros segue em validação na
[0026](../0026-validacao-operacional-mercado-livre/spec.md).
É preciso decidir o que pode avançar sem despesa adicional e em que condições
reavaliar um piloto real.

## Comportamento esperado

O responsável pelo produto consegue comparar primeiro o Pechincha.ai e depois
a página pública de ofertas, a API oficial e a alternativa de um vendedor
autorizado. Para cada fonte, distingue o que consegue consultar, o que pode
reutilizar e quanto custaria manter as ofertas atuais. A decisão informa se
cabe um piloto com histórico, uso parcial ou apenas uma demonstração fictícia.

Cada uso real exige evidência escrita para aquela finalidade, cobertura
comprovada e custo aprovado. Na dúvida, a função correspondente fica
bloqueada. Uma fonte intermediária ainda exige revisão explícita da
[0013](../0013-monitoramento-mercado-livre-brasil/spec.md). A oferta continua
distinta do preço oficial monitorado e de uma referência de pesquisa web.

## Critérios de aceite

- [ ] **AC01** — A matriz sanitizada identifica fonte, data de consulta, evidência e limites para cada canal, com a API REST de parceiros e o MCP do Pechincha.ai avaliados separadamente. Cada capacidade recebe permitido, vedado ou pendente. Acesso sem chave, OAuth e página visível não bastam para liberar coleta periódica.
- [ ] **AC02** — A comparação distingue coleta agendada, cache, imagens, links de afiliado, atribuição, exibição pública e autenticada, histórico, prazo e expurgo, cálculo de variação e envio a IA externa. O vendedor autorizado passa pela mesma análise, restrita aos anúncios que pode licenciar.
- [ ] **AC03** — Para cada canal, constam preço do plano, cota, paginação, intervalo sustentável e chamadas diárias ou a lacuna que impede determiná-los. Uma pessoa consegue refazer a estimativa e identificar se existe opção real sem custo adicional.
- [ ] **AC04** — Com amostra autorizada, são conferíveis período, seleção, total e frações e percentuais por campo e em conjunto para publicação inequívoca, preço unitário incondicional em BRL, frete separado, loja, data e validade. Sem permissão, constam o bloqueio e a cobertura não medida, sem percentual presumido.
- [ ] **AC05** — Exemplos distinguem publicação de produto de catálogo, promoção e link de saída conforme a [0031](../0031-link-catalogo-publicacao/spec.md). Identidade ambígua, preço condicionado ou validade desconhecida impedem usar o registro como evidência de preço comparável.
- [ ] **AC06** — Há uma consulta comercial pronta para revisão, sem envio, cobrindo agendamento pelo n8n, os direitos de AC02, a origem dos dados, os limites e o custo de AC03 e a disponibilidade de amostra para AC04. Evidências privadas são citadas apenas por referência sanitizada.
- [ ] **AC07** — Cada um dos três resultados tem exemplo fictício, funções liberadas e bloqueadas e condições de reavaliação. Só exibição exclui histórico local, variações próprias e IA. Licença pendente ou negada para o uso básico, qualidade insuficiente ou custo sem aprovação mantêm o piloto desligado.
- [ ] **AC08** — A decisão indica o impacto sobre #469 e #471, preserva a demonstração sintética e o acompanhamento por URL e registra o que ainda depende de revisão da 0013. Nenhum fluxo, dado operacional ou permissão é alterado nesta etapa.

## Fora de escopo

Integração, extração de páginas, mudanças em contrato, produto ou infraestrutura,
ativação de credenciais, aceite de termos, contratação e contato externo.
Não diagnosticar nem resolver a [#127](https://github.com/SamiaLuvanice/bestprice/issues/127).
Não executar outras tarefas do épico, criar monitoramentos a partir de
ofertas ou introduzir alertas, notificações, favoritos ou avaliação por IA.

## Perguntas em aberto

- O parceiro pode licenciar esses usos para MLB e fornecer a publicação de forma inequívoca, preservando o link de saída? Quais são as condições do piloto sem custo?
- Qual cobertura e frequência serão suficientes para um piloto? Os cenários de volume são ilustrativos. Até haver amostra e decisão explícita do produto, não se presume um patamar aceitável.
- A existência de anúncio próprio na conta operadora é desconhecida e não condiciona esta análise. A validação operacional continua separada.

[Análise e consulta comercial](fontes.md) · [Prompt do implementador](prompt-implementador.md)
