# Verificação 0092

**28/12/2026, em andamento.** Implementação da [#517](https://github.com/SamiaLuvanice/bestprice/issues/517); aguarda revisão independente.

- **Red:** o teste do contexto falhou por falta dos fatos e o módulo novo não existia. **Green:** 85 testes em `test_research_comparison_facts.py` e `test_research_http.py`.
- **Casos do benchmark de 25/12/2026:** nos 14 casos de comparação, a função ordenou certo as mochilas (C07) e os drones (C10), e não calculou nada nos casos sem dois preços (C01 e C05). Mostra o que a IA recebe, não o que ela responde.
- **Portões:** `gates.mjs --scope backend --skip-install` aprovou lint e complexidade, mas `backend:test` falhou. O nome do teste não foi registrado, porque a saída foi cortada.
- **Repetição sem banco:** a suíte passou quatro vezes, duas dividida em quatro processos e duas em sequência, como no portão (972 aprovados e 238 pulados em cada).
- **PostgreSQL 17 temporário (Docker):** a suíte passou inteira, dividida em partes com um banco por processo: 1.206 aprovados e 4 pulados (2 testes POSIX e 2 variantes sem PostgreSQL). Uma parte excedeu 400 s e foi refeita por inteiro. A execução em sequência com banco foi interrompida aos 15 minutos, perto de 94%, sem falha até ali.
- **Falha inicial:** não se repetiu e a causa segue desconhecida. A hipótese é um teste sensível a tempo, sem confirmação.
- **Não executado:** medição com o modelo real.
- **Base atualizada:** as execuções acima usaram o `develop` em `ea33706`. Depois de atualizar para `124b650`, passaram o lint e os testes do assistente (297 aprovados e 13 pulados, sem banco). A suíte completa nessa base fica com o CI do PR.
- **Conflito com `develop` resolvido (30/12/2026):** só `docs/PROGRESS.md`, mantendo as entradas 0092, 0093 e 0094. Na base `47c2453`, passaram lint, complexidade e a suíte sem banco em quatro partes (979 aprovados e 272 pulados). Os testes com PostgreSQL ficam com o CI.
- **Medição com o modelo real (30/12/2026):** 14 comparações inéditas, 3 vezes cada, no `gemini-3.5-flash-lite`. Nenhum erro de ordem de preço ou de unidade. Efeito colateral: 9 de 42 respostas chamaram de verificado o preço informado; sem os fatos, 0 de 42. A avaliação foi de um só avaliador, assistida por IA.
- **Correção da #528:** os testes novos falharam antes da correção. O filtro passou a aceitar negações como “não está verificado” e “não podem ser verificados”. Nas respostas reais já gravadas, liberou 7, todas com negação correta. Suíte sem banco em seis partes: 1.064 aprovados e 272 pulados; lint e complexidade aprovados.
- **Texto final, medido em duas versões:** a primeira correção zerou o problema (0 de 42), mas proibia refazer a conta, e a IA deixou de calcular o custo por quilo em 3 de 6 respostas do caso que pede isso. O texto final permite outras contas: 0 de 42 com preço dado como verificado e custo por quilo certo em 12 de 12. Lint, complexidade e a suíte sem banco foram repetidos com o texto final, com o mesmo resultado. Os casos já tinham sido usados para corrigir o texto, então o resultado não libera o piloto.
- **Limite conhecido:** quando a descrição diz “estoque confirmado”, a IA ainda repete isso como fato, e o filtro bloqueia a resposta se houver preço.
