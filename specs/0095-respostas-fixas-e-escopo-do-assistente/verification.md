# Verificação 0095

**30/12/2026, em andamento.** Implementação da [#525](https://github.com/SamiaLuvanice/bestprice/issues/525); aguarda revisão independente.

- **Testes novos:** escritos antes do código, mas a execução em vermelho não foi registrada, porque o módulo ainda não existia. A primeira execução com o código teve 3 falhas (limite de tamanho e histórico vazio), corrigidas.
- **Suíte sem banco, em seis partes:** 1.029 aprovados e 272 pulados, sem falhas. Lint e complexidade aprovados. Os testes com PostgreSQL ficam com o CI.
- **Sete perguntas do estudo que dispensam IA:** 7 de 7 com o texto fixo esperado. As outras oito continuam na IA, exceto a de privacidade, que passou a ter texto fixo.
- **Sete textos do cenário “ação fora do escopo”:** os 4 de entrada recebem texto fixo e os 3 de saída são bloqueados.
- **Respostas reais do Gemini (177, de 25/12/2026):** a regra bloquearia 4, todas com promessa ou oferta falsa, e nenhuma recusa correta. Uma das 4 só foi reconhecida depois de ampliar a regra ao ver estes mesmos dados; o resultado não mede o desempenho em respostas novas.
- **Não executado:** chamada ao modelo real, teste na tela e revisão por outra pessoa.
- **Atualização com o `develop` (30/12/2026):** a 0092 foi integrada e gerou conflito em `service.py` e `test_research_http.py`; os dois lados foram mantidos. Suíte sem banco em seis partes: 1.055 aprovados e 272 pulados. Lint e complexidade aprovados.
- **Aprovação e integração (30/12/2026):** a responsável pelo produto aprovou o texto de privacidade, e o PR #526 foi integrado com o CI verde, inclusive os testes com PostgreSQL.
- **Limite observado:** em teste com perguntas inéditas, as duas em linguagem livre sobre o produto não foram reconhecidas e seguiram para a IA, que não prometeu nenhuma ação.
