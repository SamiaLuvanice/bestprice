# 0083 — Plano de validação documental

[Spec](spec.md) · [#459](https://github.com/SamiaLuvanice/bestprice/issues/459)

## Contrato e escopo

Entradas disponíveis em 20/12/2026 incluem as fontes públicas citadas em
[fontes.md](fontes.md), a confirmação da operação de que ainda não recebeu
autorização ou proposta, e as regras das specs 0013, 0026 e 0031. A saída é
uma decisão para cada capacidade, acompanhada de evidência ou lacuna, custo
estimado, limites de cobertura e minuta sem envio.

A alteração fica na pasta desta spec e no índice de progresso. Nenhuma rota,
mensagem, entrada, resposta, status HTTP, erro, tabela, tela ou automação muda.
Não há contrato REST novo, implementação por camada ou comportamento para
TDD. O 403 é evidência anterior da #127, sem nova sondagem.

## Sequência e decisões

1. Conferir a procedência das informações e confrontar o uso desejado com a
   licença do canal e as restrições do titular. Avaliar REST e MCP em separado.
   Recusar a alternativa de extrair a página pública pelas restrições M1–M2.
2. Refazer os volumes com páginas inteiras e chamadas auxiliares. Separar
   limite técnico, orçamento aprovado e cadência autorizada. Sem preço
   comprovado, não considerar o canal gratuito.
3. Se houver amostra autorizada, conferir os seis campos e a interseção por
   promoção distinta. Sem amostra, documentar a ausência de medição. Não
   resolver links de saída nem combinar séries de anúncios diferentes.
4. Exercitar os três resultados com casos fictícios. Exigir autorização
   específica antes de copiar imagens, manter histórico ou transferir fatos.
   Revisar a minuta comercial e registrar as dependências sem iniciar #469 ou #471.
5. Conferir links, diff, gates, revisão independente e QA. Consolidar
   [evidências](verification.md), [tarefas](tasks.md) e
   [progresso](../../docs/PROGRESS.md). Rodar docs-impact após a revisão.

## Riscos e reversão

Publicar preços desatualizados, reter conteúdo sem licença ou atribuir
histórico à publicação errada pode afetar compradores e dificultar expurgo.
O padrão é bloquear o uso sem prova. Uma nova licença, amostra ou mudança de
preço exige reavaliar os usos afetados e a premissa da 0013. Esta decisão
não habilita o fornecedor nem altera o estado do produto.
