# Decisão sobre fontes de ofertas MLB

[Spec 0083](spec.md) · [#459](https://github.com/SamiaLuvanice/bestprice/issues/459) · Consulta em 20/12/2026

**Recomendação para o épico #458 — somente dados fictícios.** A operação
confirmou que ainda não há proposta ou autorização escrita. Nenhuma fonte
comprovou em conjunto direitos, cobertura e custo zero para o piloto.
Continuam bloqueadas a integração real (#469) e a homologação dependente
dela (#471). A demonstração sintética pode seguir em sua própria frente.

A primeira negociação recomendada é com o Pechincha.ai. Antes de pedir uma
chave, confirmar se ele pode fornecer a publicação MLB sem abrir o link
de saída e licenciar os usos pretendidos sem custo. Uma resposta negativa
sobre a identificação inviabiliza o histórico por anúncio mesmo com licença
para exibir. Uma fonte intermediária requer revisão explícita da exclusividade
da API oficial na 0013, limitada à descoberta e sem mudar o fluxo por URL.

## Acesso técnico e origem da evidência

Todas as fontes abaixo foram consultadas em 20/12/2026. A leitura é documental.
Nenhuma coleta de amostra, chamada autenticada ou execução agendada foi feita.

| Ref. | Canal | O que foi possível verificar | Limite para a decisão |
| --- | --- | --- | --- |
| P1 | [Pechincha.ai para desenvolvedores](https://pechincha.ai/desenvolvedores) | A REST exige chave de parceiro. Permite filtrar por loja, paginar promoções e consultar histórico de produto. O MCP é público, de leitura e voltado a assistentes. | O exemplo resumido apresenta promoção, produto, loja, preço e link curto. Não demonstra ID de publicação MLB, frete destacado ou preço incondicional. Não estender as condições da REST ao MCP. |
| P2 | [Termos](https://pechincha.ai/termos-de-uso) e [metodologia](https://pechincha.ai/como-verificamos-precos) | Os termos vedam cópia sem autorização e descrevem imagens de origens diversas. Há ofertas de usuários e de busca automatizada, links afiliados e alterações pela moderação. | Exigir comprovação da origem e do direito de redistribuir cada conteúdo. Uma verificação nas últimas 24 h não garante o preço atual. O histórico do agregador acompanha produto. |
| P3 | [Catálogo Mercado Livre](https://pechincha.ai/loja/mercado-livre), [gratuidade para consumidores](https://pechincha.ai/sobre-nos) e [comercial](https://pechincha.ai/comercial) | Há promoções e cupons vinculados à loja. A gratuidade divulgada cobre usos de consumidor. | Presença da loja não demonstra abrangência, elegibilidade das ofertas ou preço de uma licença de parceiro. |
| M1 | [Ofertas do dia](https://www.mercadolivre.com.br/ofertas/?promotion_type=DEAL_OF_THE_DAY) e [boas práticas](https://developers.mercadolivre.com.br/pt_br/boas-praticas-para-usar-a-plataforma) | A página indexada apresenta filtros de ofertas ao consumidor. A orientação oficial direciona desenvolvedores à API. | A página serve como referência de experiência. Acesso em navegador não libera robô. A referência local do ia_engineer mostra entrada de lotes do n8n para Amazon Deals BR, sem demonstrar direitos para MLB. |
| M2 | [Termos do programa MLB](https://developers.mercadolivre.com.br/pt_br/termos-e-condicoes) | As cláusulas 2, 5, 7 e 14 limitam finalidade, público, cópias, atualização, derivados e uso após revogação. A cláusula 7.6 veda scraping e robôs no site. | Não usar a página como substituta da API. A cláusula 1.13 distingue dados independentes. Verificar a procedência do parceiro antes de concluir quais restrições se aplicam. |
| M3 | [Criação de aplicação](https://developers.mercadolivre.com.br/pt_br/publicacao-de-produtos/crie-uma-aplicacao-no-mercado-livre) e [promoções do vendedor](https://developers.mercadolivre.com.br/pt_br/autenticacao-e-autorizacao/gerenciar-ofertas) | A documentação trata da gestão dos dados do vendedor e das campanhas dele. Indica indisponibilidade de APIs de gestão de afiliados e compras. | Um vendedor participante é alternativa de alcance restrito. Seu consentimento não delega direitos sobre todo o marketplace, imagens de terceiros ou conteúdo da API. |
| M4 | [Evidência da 0026 na branch da #127](https://github.com/SamiaLuvanice/bestprice/blob/dbce1c03fdf9b8a37991fec3a5dde0dfbc062210/specs/0026-validacao-operacional-mercado-livre/verification.md) e [diagnóstico oficial de 403](https://developers.mercadolivre.com.br/pt_br/guia-para-produtos/erro-403) | Em 20/10/2026 houve 403 autenticado com `access_denied` em dois anúncios. A resposta pública sem token tinha outra assinatura. | Causa específica inconclusiva. Desconhece-se se há anúncio próprio. Mesmo uma leitura própria bem-sucedida não provaria acesso a terceiros nem permissão para republicar. |

## Matriz de direitos para o BestPrice

**P** = permitido no alcance indicado. **V** = vedado na condição descrita.
**?** = pendente de evidência. As colunas remetem às fontes e à data acima.
A classificação considera o uso atual sem acordo específico. Para a página,
as vedações posteriores à coleta se referem ao material que seria obtido
por scraping. Para o vendedor, considera-se um fornecimento direto de dados
próprios. Se vierem da API oficial, aplicam-se também as restrições M2.

| Capacidade | REST P1–P3 | MCP P1–P2 | Página M1–M2 | API MLB M2–M4 | Vendedor M2–M3 |
| --- | --- | --- | --- | --- | --- |
| Consulta pontual no canal indicado | ? chave | P assistente | P humana | ? terceiros | ? acordo |
| Coleta recorrente por n8n | ? | ? | V | ? | ? |
| Cache temporário de ofertas reais | ? prazo | ? | V | ? finalidade | ? |
| Cópia de textos ou imagens sem autorização | V | V | V | V | V |
| Exibir imagens por URL | ? | ? | V | ? | ? |
| Usar link original e afiliação | ? condições | ? | V | ? | ? |
| Republicar com crédito à fonte | ? confirmar formato | ? | V | ? | ? |
| Exibir publicamente sem controle de público | ? | ? | V | V para não usuários MLB | ? |
| Exibir após login no BestPrice | ? | ? | V | ? elegibilidade | ? |
| Guardar série local de preços | ? | ? | V | ? | ? |
| Reter após expiração | ? | ? | V | ? histórico | ? |
| Manter cópias intermediárias após revogação | ? confirmar expurgo | ? | V | V | ? |
| Calcular e publicar queda, mínimo e variação | ? | ? | V | ? derivados | ? |
| Enviar fatos a provedor externo de IA | ? | ? | V | ? sem repasse autorizado | ? |

- **Pechincha.ai.** P1 recomenda cache para reduzir chamadas, mas não fixa
  retenção histórica. Reconstruir ou extrair o destino do link curto é
  **vedado** por P1. Preservar esse link. A documentação indica identificação
  por `ref`, parâmetros de
  campanha opcionais e afiliação própria via configuração pelo parceiro.
  Confirmar atribuição, remuneração e aviso exigido. Sem autorização de cópia
  (P2), a exposição de conteúdo copiado fica vedada em qualquer audiência.
- **API oficial.** As cláusulas 2 e 5.2 limitam destinatários e vedam misturar
  o conteúdo oficial com o de terceiros. Login local não prova vínculo MLB.
  Cópias intermediárias só cabem no uso permitido e devem ser eliminadas
  quando desnecessárias. Remover conteúdo que deixa de ser público, explicitar
  frequência e respeitar atualização em até 6 h para listagens e 24 h para os
  demais conteúdos (5.3). Confirmar o enquadramento da variação por publicação
  antes de operar. As estatísticas enumeradas em 5.4 exigem autorização
  expressa. Revogação obriga cessar o acesso e destruir cópias intermediárias.
- **Qualquer canal.** Sem licença para imagens, omiti-las. Sem permissão para
  histórico ou tratamento externo, bloquear essas funções inclusive em uma
  vitrine autenticada. Se houver revogação, interromper os usos afetados e
  aplicar remoção e expurgo acordados. Não inferir que um agregador possa
  transferir direitos do marketplace.

## Orçamento e cadência

| Canal | Plano, cota e paginação | Intervalo e chamadas por dia |
| --- | --- | --- |
| REST P1, P3 | Preço, franquia diária e excedente sob consulta. 300 requisições/minuto por IP, 25 promoções por página, a partir de 1. Excesso retorna 429. | Cenário de 1 h abaixo, condicionado a autorização e cota. Agora 0. |
| MCP P1 | Sem chave. Preço para uso recorrente, cota e paginação não confirmados. | Sem intervalo sustentável comprovado. Agora 0. |
| Página M1, M2 | Consulta humana sem plano de coleta aplicável. Paginação visual não define uma cota. | Nenhum intervalo permitido para scraping. 0. |
| API oficial M2–M4 | Sem plano ou paginação comprovados para descoberta geral de terceiros. A cláusula 2.2.3 admite limites e cobrança de excedente ou suspensão. | Sem volume dimensionável para esse uso. Agora 0. |
| Vendedor M2, M3 | Preço, cota e formato a negociar. Se via API, itens de campanha usam cursor e a documentação exemplifica 50 por página. | Sem acordo ou inventário, frequência indefinida. Cenário abaixo. Agora 0. |
| Dados sintéticos | R$ 0 de fornecedor, sem chave ou página externa. | 0 chamadas externas. |

**Simulação REST, sem tráfego.** Para 100 promoções fictícias por rodada e
sem detalhes, 100 ÷ 25 = 4 páginas. A cada hora, 24 × 4 = **96 chamadas/dia**.
A cada 15 minutos, 96 × 4 = **384/dia**. Com uma consulta adicional por oferta
a cada hora, 24 × (4 + 100) = **2.496/dia**. O cenário horário básico exige
ao menos 96 chamadas diárias mais margem para falhas, páginas adicionais e
outras cargas no IP. Quatro chamadas no mesmo minuto cabem no limite publicado
com IP ocioso. Isso não comprova preço, licença ou atualização na origem.
Considerar o total de páginas arredondado para cima, inclusive ao passar de
100 para 101 ofertas. Em caso de limite, reduzir o ritmo e reavaliar a
atualidade antes de exibir.

**Simulação de vendedor via API.** Uma consulta de campanhas e duas páginas
de 50 itens para uma campanha fictícia por hora dão 24 × 3 = **72/dia**,
sem detalhes ou repetições. Confirmar elegibilidade, frequência e custo.
Nenhum intervalo real fica aprovado por estas simulações. A única via sem
despesa adicional demonstrada para a etapa é a sintética.

## Cobertura e identidade

**Cobertura não medida em todos os canais.** Sem amostra autorizada não há
denominador nem percentual. O catálogo público e os exemplos de documentação
não são amostra. Se houver permissão, registrar canal, período UTC, filtro MLB,
ordenação, páginas, repetições e total de promoções distintas avaliadas.
Manter as incompletas no denominador. Para cada requisito abaixo e para a
interseção dos seis, informar contagem sobre o total e percentual. Se o total
for zero, indicar ausência de base. Não extrapolar para todo o marketplace.

| Campo | Evidência a contar |
| --- | --- |
| Publicação | Uma única publicação MLB comprovada pela fonte, separada de produto, promoção e destino. |
| Preço | Valor unitário positivo em BRL no marketplace, sem cupom, condição de pagamento, assinatura ou benefício pessoal. |
| Frete | Separado do preço ou explicitamente excluído. Ausência de informação não comprova frete grátis. |
| Loja | Mercado Livre Brasil identificado, com vendedor distinguido quando informado. |
| Data | Momento da oferta com fuso conhecido. Publicação e conferência do preço são eventos distintos. |
| Validade | Vigência verificável na observação, com expiração ou retirada identificável. |

**Exemplo fictício.** A promoção A remete ao produto B e a um link curto C.
O caminho de catálogo `/p/MLB1111111111` sozinho identifica B. Somente a
seleção inequívoca de publicação, por exemplo `pdp_filters=item_id:MLB2222222222`
em URL elegível conforme a 0031, distingue o anúncio. Dois IDs distintos
invalidam a seleção. No canal P1, pedir o ID diretamente ao parceiro.
Nunca deduzi-lo de C. Mesmo com ID, R$ 90,00 com cupom não comprova queda
frente a R$ 100,00 sem condição. O preço anterior anunciado não é medição
do BestPrice. Em P1, verificar expiração separadamente da moderação. A regra
geral de sete dias pode ser encurtada por cupom vencido ou denúncia.

## Três decisões reproduzíveis com exemplos fictícios

| Evidência hipotética | Resultado | O que continua bloqueado |
| --- | --- | --- |
| Parceiro A licencia coleta horária, link atribuído, vitrine autenticada, série por 30 dias, expurgo e cálculo. Cota cobre a carga sem gasto, amostra aprovada e revisão da 0013 concluída. | Piloto elegível nesse recorte, com histórico por publicação e variação. | Público aberto, imagens e IA sem permissão específica. A decisão não ativa a integração. |
| Parceiro B oferece exibição autenticada por meio autorizado, com identificação e validade suficientes, sem custo, após revisão da 0013. | Uso parcial, somente apresentação atual com crédito e link acordados. | Coleta agendada independente, cópia local, histórico, cálculos próprios, imagens não licenciadas e IA. Reavaliar com ampliação escrita. |
| Parceiro C fornece consultas públicas sem licença de reuso, plano ou amostra. | Só dados fictícios, situação atual. A mesma decisão vale se houver negativa, qualidade insuficiente ou custo não aprovado. | Todos os usos reais até comprovar direitos, qualidade, custo e compatibilidade com a 0013. |

Em todos os casos, manter separados o monitoramento individual por URL, a
referência web e a oferta do parceiro. Não gerar vínculos, alertas ou novas
notificações. Qualquer uso futuro pelo Mastra com IA externa depende de
permissão específica para a transferência e de avaliação própria de custo.

## Minuta para o [contato comercial](https://pechincha.ai/fale-conosco)

**Não enviada.** Envio e qualquer compromisso financeiro dependem de
autorização do responsável. Registrar eventual resposta por referência interna,
data, vigência e escopo, sem publicar conversas, contratos ou credenciais.

**Assunto — Condições de um piloto de ofertas do Mercado Livre Brasil no BestPrice**

Olá, equipe Pechincha.ai!

Estamos avaliando uma vitrine de ofertas de terceiros do Mercado Livre Brasil
no BestPrice. Gostaríamos de confirmar por escrito as condições para um piloto
sem custo e sem cobrança automática.

1. Qual canal vocês autorizam para consultas agendadas pelo n8n? A REST ou o
   MCP permitem essa finalidade? Quais são preço, franquias, paginação,
   frequência mínima entre consultas, limites por chave ou IP e excedentes?
   Como podemos impedir cobrança ao atingir o limite?
2. Qual é a procedência das ofertas MLB e quais direitos vocês podem conceder
   para republicar títulos, preços e imagens em área autenticada e em página
   pública? Há restrições do marketplace ou de vendedores? Podemos usar imagens
   por URL ou armazená-las? Quais créditos, avisos, identificadores e regras de
   afiliação se aplicam ao link curto original?
3. Podemos manter cache e histórico por publicação, calcular e exibir mínimos
   e variações? Quais são os prazos de atualização, retenção e expurgo de dados,
   cópias de segurança e derivados? Como recebemos correções, expiração,
   remoção ou revogação?
4. Vocês permitem enviar fatos de preço, data e condições, sem dados pessoais,
   a um provedor externo de IA para avaliação via Mastra? Quais limites de
   retenção, processamento e publicação do resultado se aplicam?
5. Podem fornecer uma amostra autorizada para medir cobertura e divulgar
   apenas percentuais agregados? Precisamos distinguir promoção, produto e
   publicação MLB sem desfazer o link curto, além de identificar preço unitário
   em BRL, condições, frete separado, loja, vendedor, data e validade.

Agradecemos se puderem indicar os termos aplicáveis e responder por finalidade,
inclusive quando algum uso depender de autorização adicional.

Equipe BestPrice
