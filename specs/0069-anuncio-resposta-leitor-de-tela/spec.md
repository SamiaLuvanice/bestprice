---
numero: 0069
titulo: Anúncio confiável da resposta em stream para leitores de tela
tipo: melhoria
prioridade: P3
status: pronta
toca: [frontend]
depende_de: [0068]
issue: https://github.com/SamiaLuvanice/bestprice/issues/403
agente_sugerido: frontend
---

# 0069 — Anúncio confiável da resposta em stream para leitores de tela

Issue: https://github.com/SamiaLuvanice/bestprice/issues/403

## Problema e público

Afeta quem usa o assistente de compras (BestPrice IA) com leitor de tela.

A spec 0068 definiu como a resposta em andamento é anunciada (regra 11 e AC11). Isso foi
verificado só com testes automatizados e pela inspeção do DOM, sem leitor de tela real. A revisão
apontou duas divergências:

- o `aria-busy="true"` no contêiner do texto parcial não tem efeito, porque o contêiner não está
  numa região `aria-live`;
- numa conversa nova, a região `aria-live` nasce junto com o conteúdo, e alguns leitores não
  anunciam a primeira resposta. A tela do assistente é recriada a cada navegação, inclusive na que
  acontece logo depois que a primeira resposta de uma conversa nova é concluída.

Há uma terceira consequência do mesmo desenho: como a lista de mensagens é a própria região
`aria-live`, carregar uma conversa pode fazer o leitor ler o histórico inteiro, e o aviso
"Preparando uma resposta…" também nasce já com o texto.

Severidade: P3. Melhora a acessibilidade de um fluxo que já funciona para a maioria das pessoas.

## Resultado esperado

Com NVDA ou VoiceOver, ao enviar uma mensagem, numa conversa nova ou existente, a pessoa ouve:

1. "Preparando uma resposta…";
2. nada enquanto os trechos chegam;
3. a resposta concluída, uma única vez;
4. a mensagem de erro, se o stream falhar.

Ao trocar de conversa durante o stream, nada da conversa anterior é anunciado.

## Escopo

- Inclui: os anúncios para tecnologias assistivas na tela do assistente, a remoção do atributo
  sem efeito e o registro do teste manual com leitores de tela reais.
- Não inclui: elemento visual ou animação nova (um estado visual novo exige referência no Figma);
  auditoria de acessibilidade de outras telas; mudança de contrato ou de backend.

## Regras de comportamento

1. **Região de anúncio estável:** os anúncios da tela do assistente saem de uma região
   `aria-live` que já está no DOM antes do conteúdo e que sobrevive à navegação feita pelo próprio
   envio (conversa nova → endereço da conversa criada).
2. **Ordem dos anúncios:** ao enviar, a região anuncia "Preparando uma resposta…". Os trechos do
   stream não são anunciados. Ao concluir, a região anuncia a resposta do assistente uma vez.
3. **Histórico não é anunciado:** abrir ou recarregar uma conversa não anuncia as mensagens
   existentes.
4. **Erro:** um erro durante o stream continua anunciado como alerta, com o texto de hoje.
5. **Troca de conversa ou saída da tela durante o stream:** o anúncio pendente é limpo e nada do
   envio anterior é anunciado depois.
6. **Sem efeito visual:** o texto visível ("Preparando uma resposta…", cartão parcial e mensagens)
   continua igual. Atributos ARIA sem efeito são removidos.

## Critérios de aceite

- [ ] **AC01 — Região antes do conteúdo:** a região de anúncio existe, vazia, antes do primeiro
  envio numa conversa nova, e é o mesmo nó depois da navegação para a conversa criada, onde contém
  a resposta concluída. Demonstrável por teste automatizado.
- [ ] **AC02 — Sequência de anúncios:** durante um envio, a região contém "Preparando uma
  resposta…" até o primeiro trecho, não contém nenhum trecho parcial e, ao concluir, contém a
  resposta uma vez. O cartão parcial fica fora de qualquer região `aria-live` e sem `aria-busy`.
- [ ] **AC03 — Histórico silencioso:** abrir uma conversa existente não coloca as mensagens dela
  numa região `aria-live`.
- [ ] **AC04 — Troca de conversa:** ao trocar de conversa durante o stream, a região fica vazia e
  os eventos restantes do envio anterior não chegam a ela.
- [ ] **AC05 — Erro:** um erro durante o stream aparece num elemento `role="alert"` e limpa o
  anúncio pendente.
- [ ] **AC06 — Teste manual:** roteiro executado com NVDA + Chrome (Windows) e VoiceOver + Safari
  (macOS ou iOS), numa conversa nova e numa existente, conferindo os itens do "Resultado esperado"
  e a troca de conversa. Leitor, versão, navegador, roteiro e resultado ficam em `verification.md`;
  divergências viram correção com teste de regressão.
- [ ] **AC07 — Registro na 0068:** `specs/0068-assistente-respostas-em-stream/verification.md`
  aponta para a evidência desta spec.

## Suposições e perguntas em aberto

- **Foco após navegação:** ao criar a conversa, o layout move o foco para o título da página. Em
  alguns leitores, a leitura do título pode se sobrepor ao anúncio educado da resposta. O teste
  manual (AC06) confirma; se houver perda, a correção entra nesta spec.
- **Teste manual depende da responsável:** o ambiente do agente não tem leitor de tela. AC06 fica
  pendente até a execução manual e bloqueia o status `implementada`.

## Riscos e dependências

- Depende da spec 0068 integrada.
- Exige acesso a NVDA (Windows) e ao VoiceOver (Apple).
