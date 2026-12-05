---
numero: 0071
titulo: Evidências visuais leves no repositório
tipo: melhoria
prioridade: P2
status: implementada
toca: [harness, docs, frontend]
depende_de: []
issue: https://github.com/SamiaLuvanice/bestprice/issues/409
agente_sugerido: qa
---

# 0071 — Evidências visuais leves no repositório

Issue: https://github.com/SamiaLuvanice/bestprice/issues/409

## Problema e público

A mudança afeta quem clona o repositório, cria worktrees ou roda o CI, e os agentes que
registram evidências das specs.

Hoje as evidências visuais (antes, depois, referências e capturas de verificação) entram
no Git como PNG em tamanho cheio. Muitas têm entre 1,7 e 2,5 MB. A medição de 05/12/2026
encontrou:

| Recorte | Imagens | Peso |
|---|---|---|
| Arquivos do `develop` (HEAD) | 487 | 102 MB |
| Histórico inteiro | 661 blobs | 143 MB |

Também em 05/12/2026, o pacote do repositório tinha 86 MB e o `.git` local, 120 MB.

Um binário nunca sai do histórico do Git. Por isso, cada spec visual aumenta de forma
permanente o clone, cada worktree e cada checkout do CI. O hook `check-added-large-files`
aceita arquivos de até 10 MB e não segura esse crescimento. Nenhuma regra diz onde cada
tipo de imagem deve ficar.

Severidade: P2. O fluxo não está bloqueado, mas o custo cresce a cada spec e não pode ser
desfeito sem reescrever o histórico.

## Resultado esperado

Cada tipo de imagem tem um destino definido:

| Tipo | Destino |
|---|---|
| Evidência de verificação ou revisão (antes, depois, capturas da tela pronta) | Anexo no PR. O `verification.md` registra o link do anexo, ou o nó e a versão do Figma. |
| Referência visual (inspiração, quadro do Figma) | Link para a origem. A imagem não é copiada. |
| Imagem que precisa durar no repositório (por exemplo, um diagrama citado na documentação) | Repositório, em formato otimizado e dentro do limite de tamanho. |
| Referência de teste visual (`frontend/tests/visual/__screenshots__`) | Repositório. A imagem é compactada sem perda e só muda quando a mudança visual é intencional. |

Regras para as imagens que ficam no repositório:

- Um commit que adiciona imagem acima do limite é recusado, salvo nas referências dos
  testes visuais. A mensagem explica a alternativa.
- As imagens que já estão no `develop` são otimizadas, e os links da documentação continuam
  funcionando.

## Critérios de aceite

- **AC01** — Uma regra sempre ativa do harness, em `.agents/`, define o destino de cada tipo
  de imagem da tabela. Ela também define os formatos aceitos e o limite de tamanho por
  arquivo. `AGENTS.md` e `CLAUDE.md` continuam coerentes depois do `sync.mjs`.
- **AC02** — Um commit que adiciona uma imagem acima do limite fora das referências de teste
  visual é recusado pelo hook local e pelo CI. A mensagem explica a alternativa. Uma imagem
  dentro do limite é aceita, e uma referência de teste visual atualizada também. Os três
  casos estão registrados.
- **AC03** — `docs/github-workflow.md` explica como anexar evidências ao PR, como registrar no
  `verification.md` o link do anexo ou o nó e a versão do Figma, e quando uma imagem pode
  entrar no repositório.
- **AC04** — O peso total das imagens do `develop` (HEAD) cai pelo menos pela metade em
  relação aos 102 MB medidos em 05/12/2026. Antes e depois são medidos pelo mesmo comando,
  que fica registrado.
- **AC05** — Depois da otimização, nenhum link para imagem nos Markdown do repositório
  aponta para arquivo inexistente. Os testes visuais passam com as referências compactadas.
- **AC06** — As especificações em `.agents/` que hoje mandam salvar capturas no repositório,
  como as skills de design, passam a seguir a regra do AC01.

## Fora de escopo

- Reescrever o histórico (`git filter-repo` ou BFG) e fazer force-push. O peso antigo do
  histórico continua.
- Adotar Git LFS. A cota gratuita de banda seria consumida pelos checkouts do CI.
- Mudar quais telas ou larguras os testes visuais cobrem.
- Editar o texto de specs antigas além dos links de imagem que mudarem.

## Dependências e riscos

- Converter PNG para outro formato muda nomes de arquivo, e os links em `verification.md`,
  `docs/` e `.agents/` precisam acompanhar a troca (AC05).
- Em specs antigas, a imagem é a única evidência registrada. A otimização reduz o tamanho,
  mas a imagem precisa continuar legível.
- A ferramenta de compactação usada no hook ou no CI precisa ser gratuita e rodar no Windows
  e no Linux do CI.
